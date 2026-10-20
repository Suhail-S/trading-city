"""Run the workers live against an Alpaca paper account.

    ALPACA_API_KEY=... ALPACA_SECRET_KEY=... python -m tradingcity.live

Every minute it pulls the latest 1-minute bars for each ticker and hands them to the workers; every few
seconds it re-quotes any open option so stops and trails trigger inside the minute, like the original.
State goes to DATA_DIR/state.json for the dashboard; trades and events to JSONL in the same folder.
"""
from __future__ import annotations

import json
import os
import re
import signal
import sys
import time
import traceback
from collections import defaultdict
from datetime import datetime, timedelta

from .broker import AlpacaBroker
from .config import load
from .data import AlpacaData, SESSION_END, SESSION_START
from .journal import Journal
from .options import NY, is_trading_day
from .stream import BarStream
from .worker import Worker


def log(msg: str) -> None:
    print(f"{datetime.now(NY):%Y-%m-%d %H:%M:%S}  {msg}", flush=True)


class Live:
    def __init__(self):
        key, secret = os.environ.get("ALPACA_API_KEY"), os.environ.get("ALPACA_SECRET_KEY")
        if not key or not secret:
            sys.exit("set ALPACA_API_KEY and ALPACA_SECRET_KEY")
        self.settings, cfgs = load()
        self.journal = Journal(os.environ.get("DATA_DIR", "data/live"))
        self.broker = AlpacaBroker(key, secret, paper=os.environ.get("ALPACA_PAPER", "1") != "0",
                                   option_feed=os.environ.get("ALPACA_OPTION_FEED", "indicative"))
        self.data = AlpacaData(key, secret, feed=os.environ.get("ALPACA_STOCK_FEED", "iex"))
        self.workers = [Worker(c, self.broker, self.journal) for c in cfgs]
        self.by_ticker: dict[str, list[Worker]] = defaultdict(list)
        for w in self.workers:
            self.by_ticker[w.cfg.ticker].append(w)
        self.tickers = sorted(self.by_ticker)
        if self.settings.get("one_position_per_ticker", True):
            def gate(w):
                other = next((o for o in self.by_ticker[w.cfg.ticker] if o is not w and o.position is not None), None)
                return f"{other.cfg.name} already holds {w.cfg.ticker}" if other else None
            for w in self.workers:
                w.entry_gate = gate
        self.last_bar_ts: dict[str, datetime | None] = {t: None for t in self.tickers}
        self.quote_every = float(self.settings.get("quote_interval_sec", 5))
        self.stream: BarStream | None = None
        if self.settings.get("stream", True):
            self.stream = BarStream(key, secret, self.tickers, feed=os.environ.get("ALPACA_STOCK_FEED", "iex"), log=log)
            self.stream.start()
        self.running = True
        self.error = ""
        self.bars_today: dict[str, list[dict]] = {t: [] for t in self.tickers}
        self.bars_day = None
        self.paused_path = self.journal.root / "paused.json"
        self.commands_path = self.journal.root / "commands.jsonl"
        try:
            for name in json.loads(self.paused_path.read_text()):
                for w in self.workers:
                    if w.cfg.name == name:
                        w.paused = True
        except Exception:
            pass

    # ---------- plumbing ----------
    def write_state(self, market: str) -> None:
        self.journal.write_state({
            "mode": "live", "market": market, "error": self.error,
            "generated": datetime.now(NY).isoformat(),
            "workers": [w.snapshot() for w in self.workers],
        })

    def record_bar(self, t: str, b) -> None:
        """Keep today's bars with the indicator values the dashboard charts need."""
        if self.bars_day != b.ts.date():
            self.bars_day = b.ts.date()
            self.bars_today = {k: [] for k in self.tickers}
        tape = self.by_ticker[t][0].tape
        self.bars_today[t].append({"t": b.ts.isoformat(), "o": b.open, "h": b.high, "l": b.low, "c": b.close, "v": b.volume,
                                   "vwap": round(tape.vwap.value, 4) if tape.vwap.value else None,
                                   "ema50": round(tape.ema_slow.value, 4) if tape.ema_slow.value else None})

    def write_bars(self) -> None:
        tmp = self.journal.root / "bars.json.tmp"
        tmp.write_text(json.dumps({"day": str(self.bars_day), "bars": self.bars_today}))
        os.replace(tmp, self.journal.root / "bars.json")

    def feed(self, bars_by_ticker: dict) -> int:
        n = 0
        for t, bars in bars_by_ticker.items():
            for b in bars:
                last = self.last_bar_ts[t]
                if last is not None and b.ts <= last:
                    continue
                for w in self.by_ticker[t]:
                    w.on_bar(b)
                self.record_bar(t, b)
                self.last_bar_ts[t] = b.ts
                n += 1
        if n:
            self.write_bars()
        return n

    def poll_commands(self) -> None:
        """Manual controls from the dashboard: one JSON line per command, file consumed atomically."""
        if not self.commands_path.exists():
            return
        work = self.commands_path.with_suffix(".processing")
        os.replace(self.commands_path, work)
        now = datetime.now(NY)
        for line in work.read_text().splitlines():
            try:
                cmd = json.loads(line)
            except Exception:
                continue
            targets = self.workers if cmd.get("worker") in (None, "all", "*") else [w for w in self.workers if w.cfg.name == cmd.get("worker")]
            for w in targets:
                a = cmd.get("action")
                if a == "pause":
                    w.pause(now)
                elif a == "resume":
                    w.resume(now)
                elif a == "flatten" and w.position is not None:
                    try:
                        price = self.data.latest_price(w.cfg.ticker)
                    except Exception:
                        price = w.last_price or 0.0
                    w.close_by_hand(now, price)
                log(f"command {a} -> {w.cfg.name}")
        work.unlink(missing_ok=True)
        self.paused_path.write_text(json.dumps([w.cfg.name for w in self.workers if w.paused]))

    def recover_positions(self) -> None:
        """After a restart: hand each open option position back to the worker that opened it (found via the
        journal's last entry event for that symbol with no later exit). Anything unexplained is flattened."""
        try:
            open_positions = self.broker.open_option_positions()
        except Exception as e:
            log(f"position check failed: {e}")
            return
        if not open_positions:
            return
        n = self.broker.cancel_all_open_orders()
        if n:
            log(f"cancelled {n} resting order(s) left from before the restart; adopted positions get fresh ones")
        events = self.journal.read_events(5000)
        trades = self.journal.read_trades()
        for symbol, qty in open_positions:
            entry = next((e for e in reversed(events) if e.get("kind") == "entry" and e.get("symbol") == symbol), None)
            owner = next((w for w in self.workers if entry and w.cfg.name == entry.get("worker")), None)
            closed_after = entry and any(t.get("symbol") == symbol and t.get("worker") == entry.get("worker") and t.get("exit_ts", "") > entry.get("ts", "") for t in trades)
            if owner is not None and not closed_after and owner.position is None:
                try:
                    mark = self.broker.quote(symbol).bid
                except Exception:
                    mark = float(entry.get("price", 0.0))
                m = re.search(r"\(([A-Z]+) ([0-9.]+)\)", entry.get("text", ""))
                underlying_entry = float(m.group(2)) if m else (owner.last_price or 0.0)
                side = "CALL" if symbol[-9] == "C" else "PUT"
                owner.adopt(symbol, side, qty, float(entry["price"]), datetime.fromisoformat(entry["ts"]), underlying_entry, mark)
                log(f"{owner.cfg.name}: resumed open position {symbol} x{qty} @ {float(entry['price']):.2f}")
                continue
            fill = self.broker.sell(symbol, qty)
            log(f"flattened unexplained position {symbol} x{qty} @ {fill.price:.2f}")
            who = entry.get("worker", "system") if entry else "system"
            entry_price = float(entry.get("price", fill.price)) if entry else fill.price
            entry_ts = datetime.fromisoformat(entry["ts"]) if entry else fill.ts
            pnl = (fill.price - entry_price) * 100 * qty
            self.journal.event(ts=fill.ts, worker=who, ticker=symbol[:3], kind="exit", text=f"⏱ flattened on restart {pnl:+,.0f}", symbol=symbol, price=fill.price, pnl=round(pnl, 2))
            self.journal.trade(worker=who, ticker=symbol[:3], side="CALL" if symbol[-9] == "C" else "PUT", symbol=symbol, qty=qty,
                               entry_ts=entry_ts, entry_price=entry_price, underlying_entry=None, exit_ts=fill.ts, exit_price=fill.price,
                               underlying_exit=None, held_min=max(1, int((fill.ts - entry_ts).total_seconds() // 60)),
                               how="flattened on restart", pnl=round(pnl, 2), ret=round((fill.price - entry_price) / entry_price, 4) if entry_price else 0.0,
                               day=str(fill.ts.astimezone(NY).date()))

    def warm_up(self) -> None:
        """Load the last few sessions so EMA50/ATR are ready at the open."""
        now = datetime.now(NY)
        for w in self.workers:
            w.rehydrate(now.date())
            if w.day_trades:
                log(f"{w.cfg.name}: resumed today at {w.day_pnl:+,.0f} after {w.day_trades} trades")
        self.recover_positions()
        hist = self.data.history(self.tickers, now - timedelta(days=6), now)
        for t, bars in hist.items():
            for w in self.by_ticker[t]:
                for b in bars:
                    w.tape.update(b)  # indicators only, no trading on old bars
            if bars:
                self.last_bar_ts[t] = bars[-1].ts
            log(f"{t}: warmed up on {len(bars)} bars")
        # rebuild today's chart data from the warm-up bars so the billboards are not blank after a restart
        for t, bars in hist.items():
            today = [b for b in bars if b.ts.date() == now.date()]
            tape = self.by_ticker[t][0].tape.__class__()
            older = [b for b in bars if b.ts.date() != now.date()]
            for b in older:
                tape.update(b)
            for b in today:
                tape.update(b)
                if self.bars_day != b.ts.date():
                    self.bars_day = b.ts.date(); self.bars_today = {k: [] for k in self.tickers}
                self.bars_today[t].append({"t": b.ts.isoformat(), "o": b.open, "h": b.high, "l": b.low, "c": b.close, "v": b.volume,
                                           "vwap": round(tape.vwap.value, 4) if tape.vwap.value else None,
                                           "ema50": round(tape.ema_slow.value, 4) if tape.ema_slow.value else None})
        self.write_bars()

    def poll_bars(self) -> None:
        now = datetime.now(NY)
        since = min((ts for ts in self.last_bar_ts.values() if ts), default=now - timedelta(minutes=10))
        # ask for everything after the last bar we saw, up to the last *completed* minute
        end = now.replace(second=0, microsecond=0)
        new = self.data.history(self.tickers, since + timedelta(minutes=1), end)
        n = self.feed({t: [b for b in bs if b.ts < end] for t, bs in new.items()})
        if n:
            log(f"{n} new bars")

    def drain_stream(self) -> int:
        """Feed every finished bar the stream has produced. Returns how many were new."""
        if not self.stream:
            return 0
        got: dict[str, list] = {t: [] for t in self.tickers}
        while True:
            try:
                sym, bar = self.stream.bars.get_nowait()
            except Exception:
                break
            if sym in got:
                got[sym].append(bar)
        n = self.feed(got)
        if n:
            log(f"{n} new bars (stream)")
        return n

    def poll_quotes(self) -> None:
        now = datetime.now(NY)
        for t, ws in self.by_ticker.items():
            open_ws = [w for w in ws if w.position is not None]
            if not open_ws:
                continue
            price = self.stream.last_price.get(t) if (self.stream and self.stream.alive and t in self.stream.last_price) else self.data.latest_price(t)
            for w in open_ws:
                q = self.broker.quote(w.position.symbol)
                w.on_quote(now, q, price)

    # ---------- main loop ----------
    def run(self) -> None:
        signal.signal(signal.SIGTERM, lambda *_: setattr(self, "running", False))
        signal.signal(signal.SIGINT, lambda *_: setattr(self, "running", False))
        warmed = None
        next_bar_poll = 0.0
        next_quote_poll = 0.0
        while self.running:
            try:
                now = datetime.now(NY)
                today = now.date()
                in_hours = is_trading_day(today) and SESSION_START <= now.time() < SESSION_END
                self.poll_commands()
                if not in_hours:
                    self.write_state("closed")
                    time.sleep(5)
                    continue
                if warmed != today:
                    self.warm_up()
                    warmed = today
                t = time.time()
                if self.stream is not None:
                    # at the top of each minute, close out the previous minute's bars and feed them at once
                    if now.second == 0 and t >= next_bar_poll:
                        self.stream.close_minute(now)
                        self.drain_stream()
                        next_bar_poll = (t // 60) * 60 + 1
                    else:
                        self.drain_stream()
                if (self.stream is None or not self.stream.alive) and t >= next_bar_poll and now.second >= 3:
                    # stream missing or quiet: polling fallback (also catches up any minute the stream skipped)
                    self.poll_bars()
                    next_bar_poll = (t // 60 + 1) * 60
                if t >= next_quote_poll:
                    self.poll_quotes()
                    next_quote_poll = t + self.quote_every
                self.error = ""
                if int(t) != int(getattr(self, "_last_state_write", 0)):
                    self.write_state("open"); self._last_state_write = t
                time.sleep(0.2)
            except Exception as e:  # keep running through API hiccups
                self.error = f"{type(e).__name__}: {e}"
                log(self.error)
                traceback.print_exc()
                self.write_state("open")
                time.sleep(5)
        self.write_state("stopped")
        log("stopped")


if __name__ == "__main__":
    Live().run()

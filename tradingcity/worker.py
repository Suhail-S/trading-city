"""One worker = one bot: a ticker, an entry rule, and the exit/brake rules around it.

Lifecycle each day: WATCHING -> (signal fires) IN_TRADE -> (stop / trail / time) WATCHING ... until a
daily brake flips it to OFF_DUTY: loss cap, profit goal, max trades, or end of session.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, time, timedelta

from .broker import Broker, Quote
from .indicators import Bar, Tape
from .journal import Journal
from .options import NY
from .strategy import Signal, evaluate

WATCHING, IN_TRADE, OFF_DUTY = "watching", "in_trade", "off_duty"
MULT = 100  # option contract multiplier


@dataclass
class WorkerConfig:
    name: str
    ticker: str
    strategy: str
    params: dict = field(default_factory=dict)
    contracts: int = 1
    contracts_strong: int | None = None    # size when at least strong_min_triggers agree (None = same as contracts)
    strong_min_triggers: int = 2
    dte: int = 0
    stop_pct: float = 0.20           # hard stop: option down 20% from entry
    trail_start_pct: float = 0.10    # trail arms once the option is up 10%
    trail_pct: float = 0.08          # then exits 8% below the high-water mark
    take_profit_pct: float | None = None  # optional hard target
    max_hold_min: int = 90           # time stop
    daily_loss_cap: float = 500.0    # dollars; worker turns off for the day below -cap
    daily_profit_goal: float = 1000.0  # dollars; "profit brake hit" above goal
    max_trades: int = 6
    start: str = "09:31"             # first minute it may enter
    last_entry: str = "15:00"        # no new entries after this
    force_close: str = "15:50"       # flatten anything still open
    cooldown_min: int = 3            # pause after an exit before the next entry
    enabled: bool = True
    # --- optional extras (0 / None = off) ---
    underlying_stop_atr: float = 0.0       # exit if the underlying moves this many ATRs against entry
    structure_stop_atr: float | None = None  # exit if the underlying closes this many ATRs back through the crossed line
    breakeven_pct: float | None = None     # once the option is up this much, the stop moves to entry
    resting_target: bool = False           # place the take-profit as a resting limit sell at entry (fills on a touch, in seconds)
    lock_pct: float | None = None          # "profit lock": once up this much, the stop moves up to +lock_floor_pct
    lock_floor_pct: float = 0.02           # the profit the lock guarantees (2% = sell at +2% if it comes back)
    blackout: list = field(default_factory=list)  # no new entries inside these windows, e.g. ["11:30-13:30"]

    @staticmethod
    def from_dict(d: dict) -> "WorkerConfig":
        return WorkerConfig(**d)


@dataclass
class Position:
    symbol: str
    side: str
    qty: int
    entry_price: float
    entry_ts: datetime
    underlying_entry: float
    high: float
    trail_armed: bool = False
    last_mark: float = 0.0
    line: float | None = None   # level crossed at entry (structure stop)
    atr: float = 0.0            # ATR at entry
    breakeven: bool = False
    locked: bool = False        # profit lock engaged
    tp_order_id: str | None = None   # resting take-profit order, if any
    marks: list = field(default_factory=list)   # [(ts, mark)] price path of the option while held

    def pnl(self, price: float) -> float:
        return (price - self.entry_price) * MULT * self.qty

    def ret(self, price: float) -> float:
        return (price - self.entry_price) / self.entry_price


def _t(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


class Worker:
    def __init__(self, cfg: WorkerConfig, broker: Broker, journal: Journal):
        self.cfg = cfg
        self.broker = broker
        self.journal = journal
        self.tape = Tape()
        self.status = WATCHING if cfg.enabled else OFF_DUTY
        self.off_reason = "" if cfg.enabled else "disabled"
        self.position: Position | None = None
        self.signal: Signal = Signal(None, 0.0, "waiting for data")
        self.day = None
        self.day_pnl = 0.0
        self.day_trades = 0
        self.last_exit_ts: datetime | None = None
        self.last_price: float | None = None
        self.last_ts: datetime | None = None
        self.thoughts: list[str] = []
        self.paused = False          # manual stop from the dashboard
        self.entry_gate = None       # optional callable(worker) -> reason string if entry is blocked, else None

    # ---------- helpers ----------
    def _think(self, ts: datetime, text: str, **extra) -> None:
        line = f"{ts:%H:%M}  {text}"
        self.thoughts.append(line)
        self.thoughts = self.thoughts[-30:]
        self.journal.event(ts=ts, worker=self.cfg.name, ticker=self.cfg.ticker, text=text, **extra)

    def _roll_day(self, ts: datetime) -> None:
        d = ts.date()
        if d == self.day:
            return
        if self.day is not None and self.position is not None:
            # should not happen (force_close flattens), but never carry a position across days silently
            self._exit(ts, self.last_price or 0.0, "carried overnight · closed at open")
        self.day = d
        self.day_pnl = 0.0
        self.day_trades = 0
        self.last_exit_ts = None
        if self.cfg.enabled and not self.paused:
            self.status, self.off_reason = WATCHING, ""

    def _off(self, ts: datetime, reason: str) -> None:
        self.status, self.off_reason = OFF_DUTY, reason
        self._think(ts, f"off duty · {reason}", kind="off")

    def _check_brakes(self, ts: datetime) -> None:
        if self.paused and self.status == WATCHING:
            self.status, self.off_reason = OFF_DUTY, "paused by hand"
        if self.status != WATCHING:
            return
        c = self.cfg
        if self.day_pnl <= -c.daily_loss_cap:
            self._off(ts, f"loss cap hit ({self.day_pnl:+,.0f})")
        elif self.day_pnl >= c.daily_profit_goal:
            self._off(ts, f"profit brake hit ({self.day_pnl:+,.0f})")
        elif self.day_trades >= c.max_trades:
            self._off(ts, f"max trades ({c.max_trades})")
        elif ts.time() > _t(c.last_entry):
            self._off(ts, "session over")

    def _can_enter(self, ts: datetime) -> bool:
        c = self.cfg
        if self.status != WATCHING or self.position is not None:
            return False
        if ts.time() < _t(c.start) or ts.time() > _t(c.last_entry):
            return False
        if self.last_exit_ts and ts - self.last_exit_ts < timedelta(minutes=c.cooldown_min):
            return False
        for win in c.blackout:
            a, b = win.split("-")
            if _t(a) <= ts.time() < _t(b):
                return False
        if self.entry_gate is not None:
            why = self.entry_gate(self)
            if why:
                if not self.thoughts or not self.thoughts[-1].endswith(why):
                    self._think(ts, f"standing down · {why}", kind="info")
                return False
        return True

    # ---------- entries / exits ----------
    def _enter(self, ts: datetime, side: str, price: float) -> None:
        c = self.cfg
        qty = c.contracts_strong if (c.contracts_strong and self.signal.strength >= c.strong_min_triggers) else c.contracts
        try:
            symbol = self.broker.resolve_contract(c.ticker, side, c.dte, price, ts)
            fill = self.broker.buy(symbol, qty)
        except Exception as e:  # keep the loop alive on broker hiccups
            self._think(ts, f"entry failed · {e}", kind="error")
            return
        self.position = Position(symbol, side, fill.qty, fill.price, fill.ts, price, fill.price, last_mark=fill.price,
                                 line=self.signal.line, atr=self.tape.atr.value or 0.0)
        self.status = IN_TRADE
        self.day_trades += 1
        arrow = "▲" if side == "CALL" else "▼"
        self._think(ts, f"FIRE {arrow} {side} ×{fill.qty} @ {fill.price:.2f} ({c.ticker} {price:.2f}){' · strong signal' if qty > c.contracts else ''}",
                    kind="entry", symbol=symbol, qty=fill.qty, price=fill.price)
        if c.resting_target and c.take_profit_pct:
            try:
                target = round(fill.price * (1 + c.take_profit_pct), 2)
                self.position.tp_order_id = self.broker.place_limit_sell(symbol, fill.qty, target)
                self._think(ts, f"resting sell at {target:.2f} (+{c.take_profit_pct:.0%})", kind="info")
            except Exception as e:
                self._think(ts, f"could not place resting sell · {e}", kind="error")

    def _exit(self, ts: datetime, price: float, how: str, fill=None) -> None:
        p = self.position
        if p is None:
            return
        if fill is None and p.tp_order_id:
            try:
                if not self.broker.cancel(p.tp_order_id):      # it filled while we were deciding: book that instead
                    done = self.broker.limit_status(p.tp_order_id)
                    if done:
                        fill, how = done, "take profit"
            except Exception as e:
                self._think(ts, f"cancel failed · {e}", kind="error")
            p.tp_order_id = None
        try:
            if fill is None:
                fill = self.broker.sell(p.symbol, p.qty)
            exit_price = fill.price
        except Exception as e:
            self._think(ts, f"exit failed · {e} · retrying next tick", kind="error")
            return
        pnl = p.pnl(exit_price)
        ret = p.ret(exit_price)
        self.day_pnl += pnl
        self.last_exit_ts = ts
        held = max(1, int((ts - p.entry_ts).total_seconds() // 60))
        icon = {"rode the trail": "🏄", "stopped out": "🛑", "take profit": "🎯", "lost the line": "📉", "breakeven stop": "↩", "closed by hand": "✋", "profit locked": "🔒"}.get(how, "⏱")
        self._think(ts, f"{icon} {how} {pnl:+,.0f}", kind="exit", symbol=p.symbol, price=exit_price, pnl=round(pnl, 2))
        self.journal.trade(
            worker=self.cfg.name, ticker=self.cfg.ticker, side=p.side, symbol=p.symbol, qty=p.qty,
            entry_ts=p.entry_ts, entry_price=p.entry_price, underlying_entry=p.underlying_entry,
            exit_ts=ts, exit_price=exit_price, underlying_exit=price, held_min=held,
            how=how, pnl=round(pnl, 2), ret=round(ret, 4), day=str(ts.date()),
            marks=[(m[0], m[1]) for m in p.marks[-240:]], stop=round(p.entry_price * (1 - self.cfg.stop_pct), 2),
            target=round(p.entry_price * (1 + self.cfg.take_profit_pct), 2) if self.cfg.take_profit_pct else None,
        )
        self.position = None
        self.status = WATCHING if self.cfg.enabled else OFF_DUTY
        self._check_brakes(ts)

    def _manage(self, ts: datetime, quote: Quote, underlying: float) -> None:
        """Stop / trail / target / time checks against a fresh option quote."""
        p = self.position
        if p is None:
            return
        c = self.cfg
        if p.tp_order_id:   # did the resting sell fill since the last check?
            try:
                done = self.broker.limit_status(p.tp_order_id)
            except Exception as e:
                done = None
                self._think(ts, f"order check failed · {e}", kind="error")
            if done:
                p.tp_order_id = None
                p.marks.append((ts, done.price))
                self._exit(ts, underlying, "take profit", fill=done); return
        mark = quote.bid  # what we would actually get
        p.last_mark = mark
        p.high = max(p.high, mark)
        if not p.marks or p.marks[-1][0] != ts:
            p.marks.append((ts, mark))
            if len(p.marks) > 600:
                p.marks = p.marks[-600:]
        ret = p.ret(mark)
        if ret <= -c.stop_pct:
            self._exit(ts, underlying, "stopped out"); return
        if p.breakeven and mark <= p.entry_price:
            self._exit(ts, underlying, "breakeven stop"); return
        if c.lock_pct is not None and not p.locked and p.high >= p.entry_price * (1 + c.lock_pct):
            p.locked = True
            self._think(ts, f"profit locked · floor {p.entry_price * (1 + c.lock_floor_pct):.2f}", kind="trail")
        if p.locked and mark <= p.entry_price * (1 + c.lock_floor_pct):
            self._exit(ts, underlying, "profit locked"); return
        if c.breakeven_pct is not None and not p.breakeven and p.high >= p.entry_price * (1 + c.breakeven_pct):
            p.breakeven = True
            self._think(ts, f"stop to breakeven · high {p.high:.2f}", kind="trail")
        if c.underlying_stop_atr > 0 and p.atr > 0:
            adverse = (p.underlying_entry - underlying) if p.side == "CALL" else (underlying - p.underlying_entry)
            if adverse >= c.underlying_stop_atr * p.atr:
                self._exit(ts, underlying, "stopped out"); return
        if c.structure_stop_atr is not None and p.line is not None and p.atr > 0:
            through = (p.line - underlying) if p.side == "CALL" else (underlying - p.line)
            if through >= c.structure_stop_atr * p.atr:
                self._exit(ts, underlying, "lost the line"); return
        if c.take_profit_pct is not None and ret >= c.take_profit_pct and not p.tp_order_id:
            self._exit(ts, underlying, "take profit"); return
        if not p.trail_armed and p.high >= p.entry_price * (1 + c.trail_start_pct):
            p.trail_armed = True
            self._think(ts, f"trail armed · high {p.high:.2f}", kind="trail")
        if p.trail_armed and mark <= p.high * (1 - c.trail_pct):
            self._exit(ts, underlying, "rode the trail"); return
        if ts - p.entry_ts >= timedelta(minutes=c.max_hold_min):
            self._exit(ts, underlying, "time stop"); return
        if ts.time() >= _t(c.force_close):
            self._exit(ts, underlying, "closed at bell"); return

    def adopt(self, symbol: str, side: str, qty: int, entry_price: float, entry_ts: datetime,
              underlying_entry: float, mark: float) -> None:
        """Take over a position that an earlier run of this worker opened (after a restart)."""
        self.position = Position(symbol, side, qty, entry_price, entry_ts, underlying_entry, max(entry_price, mark), last_mark=mark,
                                 atr=self.tape.atr.value or 0.0)
        self.status = IN_TRADE
        self.day_trades += 1
        self._think(datetime.now(entry_ts.tzinfo), f"resumed open {side} ×{qty} @ {entry_price:.2f} after restart", kind="info")

    # ---------- manual controls (from the dashboard) ----------
    def pause(self, ts: datetime) -> None:
        self.paused = True
        if self.status == WATCHING:
            self.status, self.off_reason = OFF_DUTY, "paused by hand"
        self._think(ts, "paused by hand · no new entries", kind="off")

    def resume(self, ts: datetime) -> None:
        self.paused = False
        if self.status == OFF_DUTY and self.off_reason == "paused by hand" and self.cfg.enabled:
            self.status, self.off_reason = WATCHING, ""
        self._think(ts, "resumed by hand", kind="info")
        self._check_brakes(ts)

    def close_by_hand(self, ts: datetime, price: float) -> bool:
        if self.position is None:
            return False
        self._exit(ts, price, "closed by hand")
        return True

    def rehydrate(self, today, now: datetime | None = None) -> None:
        """After a restart, reload today's realised P&L, trade count and last exit from the journal so
        the daily brakes and the dashboard carry on from where the previous process stopped."""
        mine = [t for t in self.journal.read_trades() if t.get("worker") == self.cfg.name and t.get("day") == str(today)]
        if self.day != today and self.position is None:
            # a new day: yesterday's "session over" / "loss cap" must not carry over (it did once, Oct 13 2026)
            self.last_exit_ts = None
            if self.cfg.enabled and not self.paused:
                self.status, self.off_reason = WATCHING, ""
        self.day = today
        self.day_pnl = round(sum(float(t["pnl"]) for t in mine), 2)
        self.day_trades = len(mine)
        if mine:
            last = max(mine, key=lambda t: t["exit_ts"])
            self.last_exit_ts = datetime.fromisoformat(last["exit_ts"])
            self.thoughts = [f"{datetime.fromisoformat(t['exit_ts']):%H:%M}  {t['how']} {float(t['pnl']):+,.0f}" for t in mine[-6:]]
            self.thoughts.append(f"{(now or datetime.now(NY)):%H:%M}  restarted · {self.day_trades} trades {self.day_pnl:+,.0f} so far today")
        self._check_brakes(now or datetime.now(NY))   # paused / loss cap / max trades / session window apply immediately

    # ---------- public API ----------
    def on_bar(self, bar: Bar) -> None:
        """Called once per completed 1-minute bar of the worker's ticker."""
        ts = bar.ts + timedelta(minutes=1)  # decisions happen at bar close
        self._roll_day(ts)
        self.tape.update(bar)
        self.last_price, self.last_ts = bar.close, ts
        if self.position is not None:
            try:
                self._manage(ts, self.broker.quote(self.position.symbol), bar.close)
            except Exception as e:
                self._think(ts, f"quote failed · {e}", kind="error")
        self._check_brakes(ts)
        self.signal = evaluate(self.cfg.strategy, self.tape, self.cfg.params)
        if self.signal.side and self._can_enter(ts):
            self._enter(ts, self.signal.side, bar.close)

    def on_quote(self, ts: datetime, quote: Quote, underlying: float) -> None:
        """Called between bars (every few seconds live) while in a trade."""
        if self.position is not None:
            self._manage(ts, quote, underlying)

    def snapshot(self) -> dict:
        p = self.position
        open_pnl = p.pnl(p.last_mark) if p else 0.0
        return {
            "name": self.cfg.name,
            "ticker": self.cfg.ticker,
            "strategy": self.cfg.strategy,
            "status": self.status,
            "off_reason": self.off_reason,
            "day": str(self.day) if self.day else None,
            "day_pnl": round(self.day_pnl, 2),
            "open_pnl": round(open_pnl, 2),
            "day_trades": self.day_trades,
            "signal": {"side": self.signal.side, "charge": round(self.signal.charge, 3), "label": self.signal.label},
            "price": self.last_price,
            "ts": self.last_ts.isoformat() if self.last_ts else None,
            "paused": self.paused,
            "position": None if p is None else {
                "symbol": p.symbol, "side": p.side, "qty": p.qty, "entry": p.entry_price,
                "mark": p.last_mark, "high": p.high, "trail_armed": p.trail_armed,
                "entry_ts": p.entry_ts.isoformat(), "underlying_entry": p.underlying_entry, "resting": bool(p.tp_order_id),
                "stop": round(p.entry_price * (1 - self.cfg.stop_pct), 2),
                "target": round(p.entry_price * (1 + self.cfg.take_profit_pct), 2) if self.cfg.take_profit_pct else None,
                "trail": round(p.high * (1 - self.cfg.trail_pct), 2) if p.trail_armed else None,
                "marks": [(m[0].isoformat(), m[1]) for m in p.marks[-240:]],
            },
            "thoughts": self.thoughts[-12:],
            "config": asdict(self.cfg),
        }

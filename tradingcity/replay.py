"""Replay the workers over historical 1-minute bars with simulated option prices.

    python -m tradingcity.replay --start 2026-09-01 --end 2026-09-30            # Alpaca history
    python -m tradingcity.replay --start 2026-09-01 --end 2026-09-30 --source csv --csv-dir data/bars
    python -m tradingcity.replay --start 2026-09-01 --end 2026-09-30 --source synthetic

Writes a fresh journal to --out (default data/replay) that the dashboard can show, and prints a summary.
Intrabar handling is pessimistic: stops are checked at the bar's adverse extreme before the close, and
trails are only checked at closes, so replay results lean conservative.
"""
from __future__ import annotations

import argparse
import os
import shutil
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from .broker import SimBroker, Quote
from .config import load
from .data import AlpacaData, bars_from_csv, synthetic_range
from .indicators import Bar
from .journal import Journal
from .options import NY, SimPricer
from .worker import Worker


def load_bars(source: str, tickers: list[str], start: date, end: date, csv_dir: str | None) -> dict[str, list[Bar]]:
    if source == "synthetic":
        seeds = {"QQQ": 760.0, "SPY": 670.0, "IWM": 240.0}
        return {t: synthetic_range(t, start, end, seeds.get(t, 100.0), seed=7) for t in tickers}
    if source == "csv":
        out = {}
        for t in tickers:
            p = Path(csv_dir or "data/bars") / f"{t}.csv"
            if not p.exists():
                raise SystemExit(f"missing {p}; expected one CSV per ticker with ts,open,high,low,close,volume")
            warm = start - timedelta(days=5)  # a few sessions of warm-up so EMA50/ATR are ready on day one
            out[t] = [b for b in bars_from_csv(p) if warm <= b.ts.date() <= end]
        return out
    key, secret = os.environ.get("ALPACA_API_KEY"), os.environ.get("ALPACA_SECRET_KEY")
    if not key or not secret:
        raise SystemExit("set ALPACA_API_KEY and ALPACA_SECRET_KEY (or use --source synthetic/csv)")
    data = AlpacaData(key, secret, feed=os.environ.get("ALPACA_STOCK_FEED", "iex"))
    # pull two extra days so EMA50 is warm on the first replay day
    s = datetime.combine(start - timedelta(days=4), datetime.min.time(), tzinfo=NY)
    e = datetime.combine(end + timedelta(days=1), datetime.min.time(), tzinfo=NY)
    return data.history(tickers, s, e)


def run(settings: dict, workers_cfg, bars: dict[str, list[Bar]], out_dir: Path, start: date) -> Journal:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    journal = Journal(out_dir)
    ivs = settings.get("iv", {})
    pricers = {t: SimPricer(iv=float(ivs.get(t, settings.get("default_iv", 0.22))),
                            spread=float(settings.get("sim_spread", 0.02))) for t in bars}
    broker = SimBroker(pricers, settings.get("strike_step", {}), commission=float(settings.get("commission_per_contract", 0.0)))
    workers = [Worker(c, broker, journal) for c in workers_cfg]
    by_ticker: dict[str, list[Worker]] = defaultdict(list)
    for w in workers:
        by_ticker[w.cfg.ticker].append(w)
    if settings.get("one_position_per_ticker", True):
        def gate(w):
            other = next((o for o in by_ticker[w.cfg.ticker] if o is not w and o.position is not None), None)
            return f"{other.cfg.name} already holds {w.cfg.ticker}" if other else None
        for w in workers:
            w.entry_gate = gate

    # merge all tickers' bars into one time-ordered stream
    stream = sorted(((b.ts, t, b) for t, bs in bars.items() for b in bs), key=lambda x: (x[0], x[1]))
    for ts, ticker, bar in stream:
        close_ts = ts + timedelta(minutes=1)
        ws = by_ticker.get(ticker, [])
        if bar.ts.date() >= start:
            # pessimistic intrabar stop check at the adverse extreme
            for w in ws:
                if w.position is not None:
                    adverse = bar.low if w.position.side == "CALL" else bar.high
                    favourable = bar.high if w.position.side == "CALL" else bar.low
                    # INTRABAR=close ignores the favourable extreme: targets fill only at a minute's close (pessimistic)
                    for px in ((adverse,) if os.environ.get("INTRABAR") == "close" else (adverse, favourable)):  # worst first, then best: stops win ties
                        if w.position is None:
                            break
                        broker.mark(ticker, px, close_ts)
                        try:
                            w.on_quote(close_ts, broker.quote(w.position.symbol), px)
                        except KeyError:
                            pass
        broker.mark(ticker, bar.close, close_ts)
        for w in ws:
            if bar.ts.date() >= start:
                w.on_bar(bar)
            else:  # warm-up days: indicators only
                w.tape.update(bar)
    journal.write_state({"mode": "replay", "generated": datetime.now(NY).isoformat(),
                         "workers": [w.snapshot() for w in workers]})
    return journal


def summarize(journal: Journal) -> str:
    trades = journal.read_trades()
    if not trades:
        return "no trades"
    days: dict[str, float] = defaultdict(float)
    per_worker: dict[str, list[float]] = defaultdict(list)
    for t in trades:
        days[t["day"]] += t["pnl"]
        per_worker[t["worker"]].append(t["pnl"])
    wins = [t["pnl"] for t in trades if t["pnl"] > 0]
    losses = [t["pnl"] for t in trades if t["pnl"] <= 0]
    total = sum(days.values())
    eq, peak, dd = 0.0, 0.0, 0.0
    for d in sorted(days):
        eq += days[d]
        peak = max(peak, eq)
        dd = min(dd, eq - peak)
    months: dict[str, list[float]] = defaultdict(list)
    for d in sorted(days):
        months[d[:7]].append(days[d])
    if len(days) > 45:  # long runs: a month-by-month table instead of every day
        lines = [
            f"{'month':<10}{'pnl':>10}{'days':>6}{'green':>7}{'worst day':>11}{'trades':>8}", "-" * 52,
            *[f"{m:<10}{sum(v):>+10,.0f}{len(v):>6}{sum(1 for x in v if x>0):>7}{min(v):>+11,.0f}{sum(1 for t in trades if t['day'][:7]==m):>8}" for m, v in months.items()],
            "-" * 52,
        ]
    else:
        lines = [
            f"{'day':<12}{'pnl':>10}{'trades':>8}", "-" * 30,
            *[f"{d:<12}{days[d]:>+10,.0f}{sum(1 for t in trades if t['day']==d):>8}" for d in sorted(days)],
            "-" * 30,
        ]
    lines += [
        f"total {total:+,.0f} over {len(days)} days · green {sum(1 for v in days.values() if v>0)} / red {sum(1 for v in days.values() if v<=0)} · green months {sum(1 for v in months.values() if sum(v)>0)}/{len(months)}",
        f"trades {len(trades)} · win rate {len(wins)/len(trades):.0%} · avg win {sum(wins)/len(wins) if wins else 0:+,.0f} · avg loss {sum(losses)/len(losses) if losses else 0:+,.0f}",
        f"best day {max(days.values()):+,.0f} · worst day {min(days.values()):+,.0f} · max drawdown {dd:,.0f}",
        "",
        "per worker:",
        *[f"  {w:<10}{sum(v):>+10,.0f}  ({len(v)} trades, {sum(1 for x in v if x>0)/len(v):.0%} wins)" for w, v in per_worker.items()],
    ]
    hows = defaultdict(int)
    for t in trades:
        hows[t["how"]] += 1
    lines.append("exits: " + ", ".join(f"{k} {v}" for k, v in sorted(hows.items(), key=lambda x: -x[1])))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", required=True, type=date.fromisoformat)
    ap.add_argument("--end", required=True, type=date.fromisoformat)
    ap.add_argument("--source", choices=["alpaca", "csv", "synthetic"], default="alpaca")
    ap.add_argument("--csv-dir", default=None)
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default=os.environ.get("REPLAY_DIR", "data/replay"))
    ap.add_argument("--save-bars", default=None, help="also write the bars to this dir as CSV (one file per ticker)")
    a = ap.parse_args(argv)
    settings, workers_cfg = load(a.config)
    tickers = sorted({w.ticker for w in workers_cfg})
    bars = load_bars(a.source, tickers, a.start, a.end, a.csv_dir)
    for t, bs in bars.items():
        print(f"{t}: {len(bs)} bars")
        if a.save_bars:
            from .data import bars_to_csv
            bars_to_csv(bs, Path(a.save_bars) / f"{t}.csv")
    journal = run(settings, workers_cfg, bars, Path(a.out), a.start)
    print()
    print(summarize(journal))
    print(f"\njournal written to {a.out}/ (point the dashboard at it with DATA_DIR={a.out})")


if __name__ == "__main__":
    main()

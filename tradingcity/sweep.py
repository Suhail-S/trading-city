"""Parameter sweep over cached CSV bars, with a train / validate split so we don't curve-fit one month.

    python3 -m tradingcity.sweep --grid grids/exits.json --train 2026-07-01:2026-08-31 --validate 2026-09-01:2026-10-07

A grid file is JSON: {"defaults": {param: [values...]}, "params": {param: [values...]}, "workers": {...}}
  defaults -> WorkerConfig fields applied to every worker (stop_pct, trail_pct, dte, start, ...)
  params   -> strategy params applied to every worker (trend_filter, confirm_atr, min_rel_volume, ...)
  workers  -> optional: {"NAME": {"enabled": [true,false]}} per-worker overrides
Every combination is run on both ranges in parallel; the table is sorted by validation profit factor.
"""
from __future__ import annotations

import argparse
import dataclasses
import itertools
import json
import os
from collections import defaultdict
from datetime import date, timedelta
from multiprocessing import Pool
from pathlib import Path

from .broker import SimBroker
from .config import load
from .data import bars_from_csv
from .journal import MemoryJournal
from .options import SimPricer
from .worker import Worker, WorkerConfig

_BARS: dict[str, list] = {}


def _init(bar_dir: str, tickers: list[str]):
    global _BARS
    _BARS = {t: bars_from_csv(Path(bar_dir) / f"{t}.csv") for t in tickers}


def _replay(settings: dict, cfgs: list[WorkerConfig], start: date, end: date) -> MemoryJournal:
    from datetime import timedelta as _td
    journal = MemoryJournal()
    ivs = settings.get("iv", {})
    pricers = {t: SimPricer(iv=float(ivs.get(t, settings.get("default_iv", 0.22))), spread=float(settings.get("sim_spread", 0.02))) for t in _BARS}
    broker = SimBroker(pricers, settings.get("strike_step", {}), commission=float(settings.get("commission_per_contract", 0.0)))
    workers = [Worker(c, broker, journal) for c in cfgs]
    by_ticker = defaultdict(list)
    for w in workers:
        by_ticker[w.cfg.ticker].append(w)
    if settings.get("one_position_per_ticker", True):
        def gate(w):
            other = next((o for o in by_ticker[w.cfg.ticker] if o is not w and o.position is not None), None)
            return f"{other.cfg.name} already holds {w.cfg.ticker}" if other else None
        for w in workers:
            w.entry_gate = gate
    warm = start - timedelta(days=5)
    stream = sorted(((b.ts, t, b) for t, bs in _BARS.items() for b in bs if warm <= b.ts.date() <= end), key=lambda x: (x[0], x[1]))
    for ts, ticker, bar in stream:
        close_ts = ts + _td(minutes=1)
        ws = by_ticker.get(ticker, [])
        live = bar.ts.date() >= start
        if live:
            for w in ws:
                if w.position is not None:
                    adverse = bar.low if w.position.side == "CALL" else bar.high
                    favourable = bar.high if w.position.side == "CALL" else bar.low
                    for px in (adverse, favourable):  # worst first, then best: stops win ties
                        if w.position is None:
                            break
                        broker.mark(ticker, px, close_ts)
                        try:
                            w.on_quote(close_ts, broker.quote(w.position.symbol), px)
                        except KeyError:
                            pass
        broker.mark(ticker, bar.close, close_ts)
        for w in ws:
            if live:
                w.on_bar(bar)
            else:
                w.tape.update(bar)
    return journal


def stats(trades: list[dict]) -> dict:
    if not trades:
        return {"pnl": 0, "trades": 0, "win": 0, "pf": 0, "avg_w": 0, "avg_l": 0, "dd": 0, "green": 0, "days": 0}
    days = defaultdict(float)
    for t in trades:
        days[t["day"]] += t["pnl"]
    wins = [t["pnl"] for t in trades if t["pnl"] > 0]
    losses = [t["pnl"] for t in trades if t["pnl"] <= 0]
    gw, gl = sum(wins), -sum(losses)
    eq = peak = dd = 0.0
    for d in sorted(days):
        eq += days[d]; peak = max(peak, eq); dd = min(dd, eq - peak)
    return {"pnl": round(sum(days.values())), "trades": len(trades), "win": round(100 * len(wins) / len(trades)),
            "pf": round(gw / gl, 2) if gl else 9.99, "avg_w": round(gw / len(wins)) if wins else 0,
            "avg_l": round(-gl / len(losses)) if losses else 0, "dd": round(dd),
            "green": sum(1 for v in days.values() if v > 0), "days": len(days)}


def _job(args):
    settings, cfg_dicts, combo, train, validate = args
    cfgs = []
    for d in cfg_dicts:
        d = dict(d); d["params"] = dict(d.get("params", {}))
        for k, v in combo.get("defaults", {}).items():
            d[k] = v
        for k, v in combo.get("params", {}).items():
            d["params"][k] = v
        for k, v in combo.get("workers", {}).get(d["name"], {}).items():
            if k == "params":
                d["params"].update(v)   # merge, so a sides= override keeps the shared filters
            else:
                d[k] = v
        cfgs.append(WorkerConfig(**d))
    out = {"combo": combo}
    out["train"] = stats(_replay(settings, cfgs, *train).read_trades())
    out["validate"] = stats(_replay(settings, cfgs, *validate).read_trades())
    return out


def expand(grid: dict) -> list[dict]:
    """Cartesian product over every listed value."""
    keys = []
    for section in ("defaults", "params"):
        for k, vals in grid.get(section, {}).items():
            keys.append((section, k, vals))
    for wname, table in grid.get("workers", {}).items():
        for k, vals in table.items():
            keys.append(("workers", (wname, k), vals))
    combos = []
    for values in itertools.product(*[k[2] for k in keys]):
        c = {"defaults": {}, "params": {}, "workers": defaultdict(dict)}
        for (section, k, _), v in zip(keys, values):
            if section == "workers":
                c["workers"][k[0]][k[1]] = v
            else:
                c[section][k] = v
        c["workers"] = dict(c["workers"])
        combos.append(c)
    return combos


def describe(combo: dict) -> str:
    parts = [f"{k}={v}" for k, v in combo["defaults"].items()] + [f"{k}={v}" for k, v in combo["params"].items()]
    parts += [f"{w}.{k}={v}" for w, t in combo["workers"].items() for k, v in t.items()]
    return " ".join(parts) or "(base)"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--grid", required=True)
    ap.add_argument("--train", required=True, help="YYYY-MM-DD:YYYY-MM-DD")
    ap.add_argument("--validate", required=True)
    ap.add_argument("--bars", default="data/bars")
    ap.add_argument("--config", default=None)
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--out", default=None, help="write full results as JSON here")
    a = ap.parse_args(argv)
    settings, cfgs = load(a.config)
    cfg_dicts = [dataclasses.asdict(c) for c in cfgs]
    tickers = sorted({c.ticker for c in cfgs})
    grid = json.loads(Path(a.grid).read_text())
    combos = expand(grid)
    tr = tuple(date.fromisoformat(x) for x in a.train.split(":"))
    va = tuple(date.fromisoformat(x) for x in a.validate.split(":"))
    print(f"{len(combos)} combinations × 2 ranges on {a.jobs} workers …", flush=True)
    with Pool(a.jobs, initializer=_init, initargs=(a.bars, tickers)) as pool:
        results = pool.map(_job, [(settings, cfg_dicts, c, tr, va) for c in combos], chunksize=1)
    results.sort(key=lambda r: (r["validate"]["pf"], r["validate"]["pnl"]), reverse=True)
    hdr = f"{'rank':>4} {'TRAIN pnl':>10} {'pf':>5} {'win':>4} {'n':>5} {'dd':>7} | {'VALID pnl':>10} {'pf':>5} {'win':>4} {'n':>5} {'dd':>7} {'green':>7}  settings"
    print(hdr); print("-" * len(hdr))
    for i, r in enumerate(results[: a.top], 1):
        t, v = r["train"], r["validate"]
        print(f"{i:>4} {t['pnl']:>+10,} {t['pf']:>5} {t['win']:>3}% {t['trades']:>5} {t['dd']:>7,} | {v['pnl']:>+10,} {v['pf']:>5} {v['win']:>3}% {v['trades']:>5} {v['dd']:>7,} {v['green']:>3}/{v['days']:<3}  {describe(r['combo'])}")
    if a.out:
        Path(a.out).write_text(json.dumps(results, indent=1))
        print(f"\nfull results -> {a.out}")


if __name__ == "__main__":
    main()

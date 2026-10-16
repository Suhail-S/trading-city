"""Dual momentum on daily bars: the slow bot.

Once a month (first trading day, at the open) rank a small set of broad ETFs by their trailing 12-month
return. Hold the top N equally, but only those that beat cash (BIL) over the same window; anything that
does not goes to BIL instead. One decision a month, nothing intraday. This is Antonacci's "dual momentum"
(relative momentum across assets + absolute momentum vs cash), the strategy with the deepest published
record of the ones we reviewed, including its bad years (2022 for momentum funds, 2023 for trend).

    python -m tradingcity.momentum backtest             # fetch daily bars, run the rules, print per-year results
    python -m tradingcity.momentum signal               # what it would hold today
"""
from __future__ import annotations

import argparse
import json
import os
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from .options import NY

UNIVERSE = ["SPY", "QQQ", "IWM", "EFA", "EEM", "VNQ", "GLD", "TLT"]
CASH = "BIL"
LOOKBACKS = [63, 126, 252]   # blended 3, 6 and 12-month returns (less whipsaw than 12m alone, less noise than 3m alone)
LOOKBACK_DAYS = max(LOOKBACKS)
TOP_N = 2
CAPITAL = float(os.environ.get("MOMENTUM_CAPITAL", "5000"))
DATA_DIR = Path(os.environ.get("MOMENTUM_DIR", "data/momentum"))


# ---------- data ----------
def fetch_daily(symbols: list[str], start: date, end: date) -> dict[str, dict[str, float]]:
    """{symbol: {YYYY-MM-DD: close}} from Alpaca (IEX feed is free; daily closes are fine from it)."""
    from alpaca.data.enums import DataFeed
    from alpaca.data.historical.stock import StockHistoricalDataClient
    from alpaca.data.requests import StockBarsRequest
    from alpaca.data.timeframe import TimeFrame

    c = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
    req = StockBarsRequest(symbol_or_symbols=symbols, timeframe=TimeFrame.Day, start=datetime.combine(start, datetime.min.time()),
                           end=datetime.combine(end, datetime.min.time()), feed=DataFeed.IEX, limit=None)
    res = c.get_stock_bars(req)
    out = {s: {} for s in symbols}
    for s in symbols:
        for b in res.data.get(s, []):
            out[s][str(b.timestamp.astimezone(NY).date())] = float(b.close)
    return out


def load_or_fetch(symbols: list[str], start: date, end: date, cache: Path) -> dict[str, dict[str, float]]:
    if cache.exists():
        data = json.loads(cache.read_text())
        have = max((max(v) for v in data.values() if v), default="")
        if have >= str(end - timedelta(days=4)) and all(s in data for s in symbols):
            return data
    data = fetch_daily(symbols, start, end)
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(data))
    return data


# ---------- rules ----------
def trailing_return(closes: dict[str, float], days: list[str], i: int, lookback: int) -> float | None:
    """Return over `lookback` trading days ending at index i of `days` (needs both closes to exist)."""
    if i - lookback < 0:
        return None
    a, b = closes.get(days[i - lookback]), closes.get(days[i])
    if not a or not b:
        return None
    return b / a - 1.0


def blended_return(closes: dict[str, float], days: list[str], i: int, lookbacks=None) -> float | None:
    vals = [trailing_return(closes, days, i, lb) for lb in (lookbacks or LOOKBACKS)]
    return None if any(v is None for v in vals) else sum(vals) / len(vals)


def decide(data: dict[str, dict[str, float]], days: list[str], i: int, top_n: int = TOP_N, lookback: int = LOOKBACK_DAYS) -> dict:
    """Target weights on day index i (using closes up to and including day i)."""
    cash_ret = blended_return(data[CASH], days, i) or 0.0
    rets = {s: blended_return(data[s], days, i) for s in UNIVERSE}
    ranked = sorted(((r, s) for s, r in rets.items() if r is not None), reverse=True)
    picks = [s for r, s in ranked[:top_n]]
    weights: dict[str, float] = defaultdict(float)
    for s in picks:
        if rets[s] > cash_ret:
            weights[s] += 1.0 / top_n
        else:
            weights[CASH] += 1.0 / top_n          # absolute momentum: loser vs cash -> cash
    while len(picks) < top_n:                     # not enough history: park in cash
        weights[CASH] += 1.0 / top_n; picks.append(CASH)
    detail = {s: {str(lb): (round(trailing_return(data[s], days, i, lb), 4) if trailing_return(data[s], days, i, lb) is not None else None) for lb in LOOKBACKS} for s in UNIVERSE + [CASH]}
    return {"weights": dict(weights), "returns": {s: (round(r, 4) if r is not None else None) for s, r in rets.items()},
            "cash_return": round(cash_ret, 4), "ranked": [s for _, s in ranked], "detail": detail, "as_of": days[i]}


def month_starts(days: list[str]) -> set[int]:
    return {i for i in range(1, len(days)) if days[i][:7] != days[i - 1][:7]}


# ---------- backtest ----------
def backtest(data: dict[str, dict[str, float]], capital: float = 5000.0, top_n: int = TOP_N, cost_bps: float = 5.0) -> dict:
    days = sorted(set.intersection(*(set(v) for v in data.values())))
    rebal = month_starts(days)
    equity, holdings, value = [], {}, capital
    trades = 0
    for i, d in enumerate(days):
        if holdings:  # mark to market with today's closes
            value = sum(q * data[s][d] for s, q in holdings.items())
        if i in rebal and i - 1 >= LOOKBACK_DAYS:
            target = decide(data, days, i - 1, top_n)["weights"]  # decided on yesterday's close, traded at today's open (~close here)
            new = {s: value * w / data[s][d] for s, w in target.items()}
            turnover = sum(abs(new.get(s, 0) * data[s][d] - holdings.get(s, 0) * data[s][d]) for s in set(new) | set(holdings)) / 2
            value -= turnover * cost_bps / 10000 * 2
            trades += sum(1 for s in set(new) | set(holdings) if abs(new.get(s, 0) - holdings.get(s, 0)) > 1e-9)
            holdings = {s: value * w / data[s][d] for s, w in target.items()}
        equity.append((d, value, dict(holdings)))
    # stats
    by_year: dict[str, list] = defaultdict(list)
    for d, v, _ in equity:
        by_year[d[:4]].append(v)
    years = {y: (vals[-1] / (by_year[str(int(y) - 1)][-1] if str(int(y) - 1) in by_year else capital) - 1) for y, vals in by_year.items()}
    peak = dd = 0.0
    for _, v, _ in equity:
        peak = max(peak, v); dd = min(dd, v / peak - 1)
    spy = {d: data["SPY"][d] for d in days}
    spy0 = spy[days[LOOKBACK_DAYS]] if len(days) > LOOKBACK_DAYS else spy[days[0]]
    n_years = max(1e-9, (date.fromisoformat(days[-1]) - date.fromisoformat(days[LOOKBACK_DAYS])).days / 365.25)
    return {"start": days[LOOKBACK_DAYS], "end": days[-1], "final": round(value, 2), "cagr": round((value / capital) ** (1 / n_years) - 1, 4),
            "max_drawdown": round(dd, 4), "years": {y: round(r, 4) for y, r in years.items()}, "rebalances": len([i for i in rebal if i >= LOOKBACK_DAYS]),
            "trades": trades, "spy_cagr": round((spy[days[-1]] / spy0) ** (1 / n_years) - 1, 4), "equity": [(d, round(v, 2)) for d, v, _ in equity[::5]],
            "last_holdings": equity[-1][2]}


# ---------- live ----------
class Live:
    """Once a day at 09:35 ET: refresh closes, and on the first trading day of a month rebalance the $CAPITAL slice
    of the paper account with fractional (notional) market orders. State: DATA_DIR/state.json, trades.jsonl."""

    def __init__(self):
        from alpaca.trading.client import TradingClient
        self.trading = TradingClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"], paper=True)
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.state_path, self.trades_path = DATA_DIR / "state.json", DATA_DIR / "trades.jsonl"
        self.state = json.loads(self.state_path.read_text()) if self.state_path.exists() else {
            "capital": CAPITAL, "cash": CAPITAL, "holdings": {}, "last_rebalance": None, "equity": [], "started": str(date.today())}

    def log(self, msg):
        print(f"{datetime.now(NY):%Y-%m-%d %H:%M:%S}  {msg}", flush=True)

    def prices_now(self, symbols):
        from alpaca.data.enums import DataFeed
        from alpaca.data.historical.stock import StockHistoricalDataClient
        from alpaca.data.requests import StockLatestTradeRequest
        c = StockHistoricalDataClient(os.environ["ALPACA_API_KEY"], os.environ["ALPACA_SECRET_KEY"])
        tr = c.get_stock_latest_trade(StockLatestTradeRequest(symbol_or_symbols=symbols, feed=DataFeed.IEX))
        return {s: float(tr[s].price) for s in symbols if s in tr}

    def order(self, symbol, notional, side):
        from alpaca.trading.enums import OrderSide, TimeInForce
        from alpaca.trading.requests import MarketOrderRequest
        o = self.trading.submit_order(MarketOrderRequest(symbol=symbol, notional=round(notional, 2), side=OrderSide.BUY if side == "buy" else OrderSide.SELL,
                                                         time_in_force=TimeInForce.DAY, client_order_id=f"mom-{symbol}-{datetime.now(NY):%Y%m%d%H%M%S}"))
        import time as _t
        for _ in range(60):
            o = self.trading.get_order_by_id(o.id)
            if str(o.status).lower().split(".")[-1] == "filled" and o.filled_avg_price:
                return float(o.filled_qty), float(o.filled_avg_price)
            _t.sleep(1)
        raise RuntimeError(f"{side} {symbol} not filled: {o.status}")

    def sell_qty(self, symbol, qty):
        from alpaca.trading.enums import OrderSide, TimeInForce
        from alpaca.trading.requests import MarketOrderRequest
        o = self.trading.submit_order(MarketOrderRequest(symbol=symbol, qty=round(qty, 6), side=OrderSide.SELL, time_in_force=TimeInForce.DAY,
                                                         client_order_id=f"mom-{symbol}-{datetime.now(NY):%Y%m%d%H%M%S}"))
        import time as _t
        for _ in range(60):
            o = self.trading.get_order_by_id(o.id)
            if str(o.status).lower().split(".")[-1] == "filled" and o.filled_avg_price:
                return float(o.filled_qty), float(o.filled_avg_price)
            _t.sleep(1)
        raise RuntimeError(f"sell {symbol} not filled: {o.status}")

    def record(self, **rec):
        with self.trades_path.open("a") as f:
            f.write(json.dumps(rec) + "\n")

    def rebalance(self, target: dict, prices: dict, decision: dict):
        st = self.state
        equity = st["cash"] + sum(q * prices[s] for s, q in st["holdings"].items())
        want = {s: equity * w for s, w in target.items()}
        # sells first (anything not wanted, or over-weight by more than $25), then buys
        for s, q in list(st["holdings"].items()):
            have = q * prices[s]
            if s not in want or have - want[s] > 25:
                sell_q = q if s not in want else (have - want[s]) / prices[s]
                fq, fp = self.sell_qty(s, sell_q)
                st["cash"] += fq * fp; st["holdings"][s] = q - fq
                if st["holdings"][s] < 1e-6: del st["holdings"][s]
                self.record(ts=datetime.now(NY).isoformat(), symbol=s, side="sell", qty=fq, price=fp, value=round(fq * fp, 2), reason="rebalance")
                self.log(f"sold {fq:.4f} {s} @ {fp:.2f}")
        for s, v in want.items():
            have = st["holdings"].get(s, 0) * prices[s]
            if v - have > 25:
                fq, fp = self.order(s, min(v - have, st["cash"] - 1), "buy")
                st["cash"] -= fq * fp; st["holdings"][s] = st["holdings"].get(s, 0) + fq
                self.record(ts=datetime.now(NY).isoformat(), symbol=s, side="buy", qty=fq, price=fp, value=round(fq * fp, 2), reason="rebalance")
                self.log(f"bought {fq:.4f} {s} @ {fp:.2f}")
        st["last_rebalance"] = str(date.today()); st["last_target"] = target; st["last_decision"] = decision

    def reconcile(self):
        """Holdings come from the broker's positions (the options bots hold no shares, so every share in the
        universe is ours); cash is the slice's capital minus what those shares cost plus every sale recorded."""
        st = self.state
        pos = {p.symbol: (float(p.qty), float(p.avg_entry_price)) for p in self.trading.get_all_positions()
               if p.symbol in UNIVERSE + [CASH] and not str(getattr(p, "asset_class", "")).lower().endswith("option")}
        sells = buys = 0.0
        if self.trades_path.exists():
            for line in self.trades_path.read_text().splitlines():
                if not line.strip():
                    continue
                t = json.loads(line)
                if t["side"] == "sell": sells += t["value"]
                else: buys += t["value"]
        cost_now = sum(q * avg for q, avg in pos.values())
        st["holdings"] = {s: q for s, (q, _) in pos.items()}
        st["avg_entry"] = {s: avg for s, (_, avg) in pos.items()}
        st["cash"] = round(st["capital"] - cost_now - max(0.0, buys - sells - cost_now), 2)   # realised P&L stays in cash
        st["cash"] = round(st["capital"] + sells - buys, 2) if (buys or sells) else st["capital"]

    def tick(self):
        """One daily pass. Returns True if it traded."""
        self.reconcile()
        symbols = UNIVERSE + [CASH]
        data = load_or_fetch(symbols, date(2016, 1, 1), date.today() + timedelta(days=1), DATA_DIR / "daily.json")
        days = sorted(set.intersection(*(set(v) for v in data.values())))
        decision = decide(data, days, len(days) - 1)
        prices = self.prices_now(symbols)
        st = self.state
        today = date.today()
        first_of_month = days and days[-1][:7] == str(today)[:7] and not any(d[:7] == str(today)[:7] and d < str(today) for d in days) or st["last_rebalance"] is None
        traded = False
        if (first_of_month or st["last_rebalance"] is None) and st["last_rebalance"] != str(today):
            self.log(f"rebalance day · target {decision['weights']}")
            self.rebalance(decision["weights"], prices, decision); traded = True
        equity = st["cash"] + sum(q * prices.get(s, 0) for s, q in st["holdings"].items())
        st["equity"] = [e for e in st["equity"] if e[0] != str(today)] + [[str(today), round(equity, 2)]]
        st["marks"] = {s: {"qty": q, "price": prices.get(s), "value": round(q * prices.get(s, 0), 2)} for s, q in st["holdings"].items()}
        st["equity_now"] = round(equity, 2); st["pnl"] = round(equity - st["capital"], 2)
        st["decision"] = decision; st["updated"] = datetime.now(NY).isoformat()
        nxt = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
        st["next_rebalance"] = str(nxt)
        self.state_path.write_text(json.dumps(st, indent=1))
        return traded

    def run(self):
        import time as _t
        from .options import is_trading_day
        self.log(f"momentum bot up · ${self.state['capital']:,.0f} slice · holdings {self.state['holdings']}")
        done_day = None
        while True:
            now = datetime.now(NY)
            if is_trading_day(now.date()) and now.time() >= datetime.strptime("09:35", "%H:%M").time() and done_day != now.date():
                try:
                    self.tick(); done_day = now.date()
                except Exception as e:
                    self.log(f"tick failed: {e}")
                    _t.sleep(300); continue
            _t.sleep(60)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["backtest", "signal", "live", "once"])
    ap.add_argument("--capital", type=float, default=5000.0)
    ap.add_argument("--top", type=int, default=TOP_N)
    ap.add_argument("--since", default="2016-01-01")
    a = ap.parse_args(argv)
    symbols = UNIVERSE + [CASH]
    data = load_or_fetch(symbols, date.fromisoformat(a.since), date.today() + timedelta(days=1), DATA_DIR / "daily.json")
    days = sorted(set.intersection(*(set(v) for v in data.values())))
    if a.cmd == "live":
        Live().run(); return
    if a.cmd == "once":
        print("traded" if Live().tick() else "no trade today"); return
    if a.cmd == "signal":
        d = decide(data, days, len(days) - 1, a.top)
        print(f"as of {days[-1]}: hold {d['weights']}")
        for s in d["ranked"]: print(f"  {s:<4} blend {d["returns"][s]:+.1%}{'  < cash' if d['returns'][s] <= d['cash_return'] else ''}")
        print(f"  cash (BIL) blend {d['cash_return']:+.1%}")
        return
    r = backtest(data, a.capital, a.top)
    print(f"dual momentum top {a.top} of {UNIVERSE} vs {CASH}, ${a.capital:,.0f} start, {r['start']} -> {r['end']}")
    print(f"final ${r['final']:,.0f} · CAGR {r['cagr']:+.1%} · max drawdown {r['max_drawdown']:+.1%} · {r['rebalances']} rebalances, {r['trades']} orders · SPY buy&hold CAGR {r['spy_cagr']:+.1%}")
    for y, v in sorted(r["years"].items()): print(f"  {y}: {v:+.1%}")
    print("holding now:", {s: round(q, 3) for s, q in r["last_holdings"].items()})


if __name__ == "__main__":
    main()

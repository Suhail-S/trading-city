"""1-minute bar sources: Alpaca (live + history), CSV files, and a synthetic generator for self-tests."""
from __future__ import annotations

import csv
import math
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

from .indicators import Bar
from .options import NY, is_trading_day

SESSION_START, SESSION_END = time(9, 30), time(16, 0)


def in_session(ts: datetime) -> bool:
    t = ts.astimezone(NY).time()
    return SESSION_START <= t < SESSION_END


def bars_from_csv(path: str | Path) -> list[Bar]:
    """Columns: ts (ISO 8601, tz-aware or NY local), open, high, low, close, volume."""
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            ts = datetime.fromisoformat(row["ts"])
            ts = ts.replace(tzinfo=NY) if ts.tzinfo is None else ts.astimezone(NY)
            out.append(Bar(ts, float(row["open"]), float(row["high"]), float(row["low"]),
                           float(row["close"]), float(row.get("volume") or 0)))
    out.sort(key=lambda b: b.ts)
    return [b for b in out if in_session(b.ts)]


def bars_to_csv(bars: list[Bar], path: str | Path) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ts", "open", "high", "low", "close", "volume"])
        for b in bars:
            w.writerow([b.ts.isoformat(), b.open, b.high, b.low, b.close, b.volume])


def synthetic_day(d: date, start_price: float, seed: int, daily_vol: float = 0.012,
                  drift: float = 0.0) -> list[Bar]:
    """A plausible random-walk session: 390 one-minute bars with a U-shaped volume profile."""
    rng = random.Random(seed)
    per_min = daily_vol / math.sqrt(390)
    price = start_price
    out = []
    t = datetime.combine(d, SESSION_START, tzinfo=NY)
    for i in range(390):
        o = price
        moves = [rng.gauss(drift / (390 * 4), per_min / 2) for _ in range(4)]  # 4 sub-steps per minute
        path = [o]
        for m in moves:
            path.append(path[-1] * (1 + m))
        c = path[-1]
        hi, lo = max(path), min(path)
        u = abs(i - 195) / 195
        vol = 20000 + 60000 * u * u + rng.random() * 5000
        out.append(Bar(t, round(o, 2), round(hi, 2), round(lo, 2), round(c, 2), round(vol)))
        price = c
        t += timedelta(minutes=1)
    return out


def synthetic_range(ticker: str, start: date, end: date, start_price: float, seed: int = 0) -> list[Bar]:
    bars, d, price, k = [], start, start_price, 0
    while d <= end:
        if is_trading_day(d):
            day = synthetic_day(d, price, hash((ticker, seed, k)) & 0xFFFF, drift=0.002)
            bars.extend(day)
            price = day[-1].close * (1 + random.Random(seed + k).gauss(0, 0.004))  # overnight gap
            k += 1
        d += timedelta(days=1)
    return bars


class AlpacaData:
    """Stock minute bars from Alpaca's data API (IEX feed is free on paper accounts)."""

    def __init__(self, api_key: str, secret_key: str, feed: str = "iex"):
        from alpaca.data.historical.stock import StockHistoricalDataClient

        self.client = StockHistoricalDataClient(api_key, secret_key)
        self.feed = feed

    def history(self, tickers: list[str], start: datetime, end: datetime) -> dict[str, list[Bar]]:
        from alpaca.data.enums import DataFeed
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame

        req = StockBarsRequest(symbol_or_symbols=tickers, timeframe=TimeFrame.Minute, start=start, end=end,
                               feed=DataFeed(self.feed), limit=None)
        res = self.client.get_stock_bars(req)
        out: dict[str, list[Bar]] = {t: [] for t in tickers}
        for t in tickers:
            for b in res.data.get(t, []):
                ts = b.timestamp.astimezone(NY)
                if in_session(ts):
                    out[t].append(Bar(ts, float(b.open), float(b.high), float(b.low), float(b.close), float(b.volume)))
            out[t].sort(key=lambda x: x.ts)
        return out

    def latest_price(self, ticker: str) -> float:
        from alpaca.data.enums import DataFeed
        from alpaca.data.requests import StockLatestTradeRequest

        tr = self.client.get_stock_latest_trade(StockLatestTradeRequest(symbol_or_symbols=ticker, feed=DataFeed(self.feed)))
        return float(tr[ticker].price)

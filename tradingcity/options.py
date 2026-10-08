"""Option contract selection and a Black-Scholes pricer used by the simulated broker.

Live trading quotes real contracts from the broker; replay/backtests do not have free minute-level
option prices, so they price the chosen ATM contract with Black-Scholes from the underlying bar and a
per-ticker implied-vol assumption. That is an estimate: good enough to compare rules, not to promise P&L.
"""
from __future__ import annotations

import math
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
MARKET_CLOSE = time(16, 0)

# NYSE full-day holidays (extend as needed). Weekends are skipped automatically.
HOLIDAYS = {
    date(2025, 1, 1), date(2025, 1, 9), date(2025, 1, 20), date(2025, 2, 17), date(2025, 4, 18), date(2025, 5, 26),
    date(2025, 6, 19), date(2025, 7, 4), date(2025, 9, 1), date(2025, 11, 27), date(2025, 12, 25),
    date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 4, 3), date(2026, 5, 25),
    date(2026, 6, 19), date(2026, 7, 3), date(2026, 9, 7), date(2026, 11, 26), date(2026, 12, 25),
    date(2027, 1, 1), date(2027, 1, 18), date(2027, 2, 15), date(2027, 3, 26), date(2027, 5, 31),
    date(2027, 6, 18), date(2027, 7, 5), date(2027, 9, 6), date(2027, 11, 25), date(2027, 12, 24),
}


def is_trading_day(d: date) -> bool:
    return d.weekday() < 5 and d not in HOLIDAYS


def next_trading_day(d: date) -> date:
    d = d + timedelta(days=1)
    while not is_trading_day(d):
        d += timedelta(days=1)
    return d


def pick_expiry(now: datetime, dte: int) -> date:
    """0 -> today's expiry (QQQ/SPY/IWM list daily expirations), 1 -> next trading day, etc."""
    d = now.astimezone(NY).date()
    if not is_trading_day(d):
        d = next_trading_day(d)
    for _ in range(dte):
        d = next_trading_day(d)
    return d


def pick_strike(price: float, step: float = 1.0) -> float:
    return round(round(price / step) * step, 2)


def occ_symbol(underlying: str, expiry: date, side: str, strike: float) -> str:
    """OCC symbol as brokers use it, e.g. QQQ251008C00760000."""
    cp = "C" if side == "CALL" else "P"
    return f"{underlying.upper()}{expiry:%y%m%d}{cp}{int(round(strike * 1000)):08d}"


def parse_occ(symbol: str) -> tuple[str, date, str, float]:
    tail = symbol[-15:]
    root = symbol[:-15]
    exp = datetime.strptime(tail[:6], "%y%m%d").date()
    side = "CALL" if tail[6] == "C" else "PUT"
    strike = int(tail[7:]) / 1000.0
    return root, exp, side, strike


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def bs_price(S: float, K: float, T_years: float, sigma: float, side: str, r: float = 0.04) -> float:
    """Black-Scholes European price. For T -> 0 returns intrinsic value."""
    if T_years <= 0 or sigma <= 0:
        return max(0.0, S - K) if side == "CALL" else max(0.0, K - S)
    sq = sigma * math.sqrt(T_years)
    d1 = (math.log(S / K) + (r + 0.5 * sigma * sigma) * T_years) / sq
    d2 = d1 - sq
    if side == "CALL":
        return S * _norm_cdf(d1) - K * math.exp(-r * T_years) * _norm_cdf(d2)
    return K * math.exp(-r * T_years) * _norm_cdf(-d2) - S * _norm_cdf(-d1)


def years_to_expiry(now: datetime, expiry: date) -> float:
    """Time to the 4pm close on expiry day, in years (365-day basis, minute resolution)."""
    end = datetime.combine(expiry, MARKET_CLOSE, tzinfo=NY)
    secs = (end - now.astimezone(NY)).total_seconds()
    return max(secs, 0.0) / (365.0 * 24 * 3600)


class SimPricer:
    """Marks an option from the underlying price. iv is annualised implied vol for ATM short-dated
    contracts (QQQ ~0.20-0.25 in a calm tape, higher on event days)."""

    def __init__(self, iv: float = 0.22, spread: float = 0.02, min_price: float = 0.01):
        self.iv = iv
        self.spread = spread
        self.min_price = min_price

    def mid(self, symbol: str, underlying_price: float, now: datetime) -> float:
        _, exp, side, strike = parse_occ(symbol)
        T = years_to_expiry(now, exp)
        return max(self.min_price, bs_price(underlying_price, strike, T, self.iv, side))

    def quote(self, symbol: str, underlying_price: float, now: datetime) -> tuple[float, float]:
        m = self.mid(symbol, underlying_price, now)
        half = self.spread / 2.0
        return max(self.min_price, round(m - half, 2)), round(m + half, 2)

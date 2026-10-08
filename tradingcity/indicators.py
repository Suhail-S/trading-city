"""Pure-Python incremental indicators on 1-minute bars (no numpy needed)."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Bar:
    ts: datetime  # tz-aware, America/New_York, bar *start* time
    open: float
    high: float
    low: float
    close: float
    volume: float


class EMA:
    """Exponential moving average seeded with an SMA of the first n values."""

    def __init__(self, n: int):
        self.n = n
        self.k = 2.0 / (n + 1)
        self.value: float | None = None
        self._seed_sum = 0.0
        self._count = 0

    def update(self, x: float) -> float | None:
        if self.value is None:
            self._count += 1
            self._seed_sum += x
            if self._count >= self.n:
                self.value = self._seed_sum / self.n
        else:
            self.value = x * self.k + self.value * (1.0 - self.k)
        return self.value

    @property
    def ready(self) -> bool:
        return self.value is not None


class VWAP:
    """Session volume-weighted average price; resets on a new trading date."""

    def __init__(self):
        self.value: float | None = None
        self._pv = 0.0
        self._v = 0.0
        self._date = None

    def update(self, bar: Bar) -> float | None:
        d = bar.ts.date()
        if d != self._date:
            self._date, self._pv, self._v = d, 0.0, 0.0
        typical = (bar.high + bar.low + bar.close) / 3.0
        self._pv += typical * bar.volume
        self._v += bar.volume
        self.value = self._pv / self._v if self._v > 0 else bar.close
        return self.value

    @property
    def ready(self) -> bool:
        return self.value is not None


class ATR:
    """Wilder's average true range."""

    def __init__(self, n: int = 14):
        self.n = n
        self.value: float | None = None
        self._prev_close: float | None = None
        self._seed: list[float] = []

    def update(self, bar: Bar) -> float | None:
        if self._prev_close is None:
            tr = bar.high - bar.low
        else:
            tr = max(bar.high - bar.low, abs(bar.high - self._prev_close), abs(bar.low - self._prev_close))
        self._prev_close = bar.close
        if self.value is None:
            self._seed.append(tr)
            if len(self._seed) >= self.n:
                self.value = sum(self._seed) / self.n
        else:
            self.value = (self.value * (self.n - 1) + tr) / self.n
        return self.value

    @property
    def ready(self) -> bool:
        return self.value is not None and self.value > 0


class Tape:
    """Rolling indicator state for one ticker. Feed it bars in order."""

    def __init__(self, ema_fast: int = 9, ema_slow: int = 50, atr_n: int = 14):
        self.ema_fast = EMA(ema_fast)
        self.ema_slow = EMA(ema_slow)
        self.vwap = VWAP()
        self.atr = ATR(atr_n)
        self.last: Bar | None = None
        self.prev: Bar | None = None
        # previous-bar indicator values, needed to detect crosses
        self.prev_ema_fast: float | None = None
        self.prev_ema_slow: float | None = None
        self.prev_vwap: float | None = None
        self.bars_today = 0
        self.ema_slow_hist: deque[float] = deque(maxlen=60)   # for slope filters
        self.vol_hist: deque[float] = deque(maxlen=20)        # for volume filters
        self.closes: deque[float] = deque(maxlen=60)
        self.vwaps: deque[float] = deque(maxlen=60)
        self.or_minutes = 15                                  # opening range length
        self.or_high: float | None = None
        self.or_low: float | None = None

    def update(self, bar: Bar) -> None:
        if self.last is not None and bar.ts.date() != self.last.ts.date():
            self.bars_today = 0
            self.or_high = self.or_low = None
        self.prev, self.last = self.last, bar
        self.prev_ema_fast = self.ema_fast.value
        self.prev_ema_slow = self.ema_slow.value
        self.prev_vwap = self.vwap.value
        self.ema_fast.update(bar.close)
        self.ema_slow.update(bar.close)
        self.vwap.update(bar)
        self.atr.update(bar)
        self.bars_today += 1
        if self.ema_slow.value is not None:
            self.ema_slow_hist.append(self.ema_slow.value)
        self.vol_hist.append(bar.volume)
        self.closes.append(bar.close)
        self.vwaps.append(self.vwap.value)
        if self.bars_today <= self.or_minutes:
            self.or_high = bar.high if self.or_high is None else max(self.or_high, bar.high)
            self.or_low = bar.low if self.or_low is None else min(self.or_low, bar.low)

    @property
    def or_ready(self) -> bool:
        return self.or_high is not None and self.bars_today > self.or_minutes

    def vwap_crosses(self, lookback: int = 20) -> int:
        """How many times the close flipped sides of VWAP over the last `lookback` bars (chop measure)."""
        cs, vs = list(self.closes)[-lookback:], list(self.vwaps)[-lookback:]
        n, prev = 0, 0
        for c, v in zip(cs, vs):
            sgn = 1 if c > v else -1 if c < v else 0
            if sgn and prev and sgn != prev:
                n += 1
            if sgn:
                prev = sgn
        return n

    def ema_slope_atr(self, bars: int = 10) -> float | None:
        """EMA50 change over the last `bars` bars, in ATRs. Positive = rising."""
        h = self.ema_slow_hist
        if len(h) <= bars or not self.atr.ready:
            return None
        return (h[-1] - h[-1 - bars]) / self.atr.value

    def rel_volume(self) -> float:
        """Last bar's volume relative to the 20-bar average (1.0 = average)."""
        if len(self.vol_hist) < 5 or not self.last:
            return 1.0
        avg = sum(self.vol_hist) / len(self.vol_hist)
        return self.last.volume / avg if avg > 0 else 1.0

    @property
    def ready(self) -> bool:
        return (
            self.last is not None
            and self.prev is not None
            and self.ema_slow.ready
            and self.ema_fast.ready
            and self.atr.ready
            and self.prev_ema_slow is not None
            and self.prev_vwap is not None
        )

"""Live 1-minute bars built from Alpaca's trade stream, so a bar is ready the instant its minute ends.

The stream runs in a background thread. Each trade updates the current minute's open/high/low/close/volume;
when the clock passes into the next minute, the finished bar is pushed onto a queue and the main loop picks it
up immediately, instead of asking the REST API a few seconds later. If the stream is silent for too long the
main loop falls back to polling, so a dropped socket can never stall the bots.
"""
from __future__ import annotations

import asyncio
import queue
import threading
import time
from datetime import datetime, timedelta

from .indicators import Bar
from .options import NY


class BarStream:
    def __init__(self, api_key: str, secret_key: str, symbols: list[str], feed: str = "iex", log=print):
        self.api_key, self.secret_key, self.symbols, self.feed, self.log = api_key, secret_key, list(symbols), feed, log
        self.bars: "queue.Queue[tuple[str, Bar]]" = queue.Queue()
        self._cur: dict[str, dict] = {}          # symbol -> building bar
        self._lock = threading.Lock()
        self.last_trade_at = 0.0                 # wall clock of the last trade seen (any symbol)
        self.last_price: dict[str, float] = {}
        self._thread: threading.Thread | None = None
        self._stream = None

    # ---------- bar building ----------
    def _on_trade(self, symbol: str, price: float, size: float, ts: datetime) -> None:
        ts = ts.astimezone(NY)
        minute = ts.replace(second=0, microsecond=0)
        with self._lock:
            cur = self._cur.get(symbol)
            if cur and cur["minute"] != minute:
                self._flush(symbol, cur)
                cur = None
            if cur is None:
                cur = self._cur[symbol] = {"minute": minute, "o": price, "h": price, "l": price, "c": price, "v": 0.0}
            cur["h"] = max(cur["h"], price); cur["l"] = min(cur["l"], price); cur["c"] = price; cur["v"] += size
            self.last_price[symbol] = price
            self.last_trade_at = time.time()

    def _flush(self, symbol: str, cur: dict) -> None:
        self.bars.put((symbol, Bar(cur["minute"], cur["o"], cur["h"], cur["l"], cur["c"], cur["v"])))

    def close_minute(self, now: datetime) -> None:
        """Called by the main loop right after a minute boundary: flush any bar whose minute has ended, even if
        no trade has arrived yet in the new minute (quiet symbols)."""
        boundary = now.astimezone(NY).replace(second=0, microsecond=0)
        with self._lock:
            for symbol, cur in list(self._cur.items()):
                if cur["minute"] < boundary:
                    self._flush(symbol, cur)
                    del self._cur[symbol]

    # ---------- the websocket thread ----------
    def start(self) -> None:
        from alpaca.data.enums import DataFeed
        from alpaca.data.live.stock import StockDataStream

        def run():
            backoff = 2
            while True:
                try:
                    self._stream = StockDataStream(self.api_key, self.secret_key, feed=DataFeed(self.feed))

                    async def handler(t):
                        try:
                            self._on_trade(t.symbol, float(t.price), float(t.size), t.timestamp)
                        except Exception as e:  # never let one bad message kill the stream
                            self.log(f"stream: bad trade message {e}")

                    self._stream.subscribe_trades(handler, *self.symbols)
                    self.log(f"stream: connecting ({self.feed}) for {', '.join(self.symbols)}")
                    self._stream.run()        # blocks until the socket closes
                    self.log("stream: closed, reconnecting")
                    backoff = 2
                except Exception as e:
                    self.log(f"stream: {e} · retry in {backoff}s")
                    time.sleep(backoff); backoff = min(backoff * 2, 60)

        self._thread = threading.Thread(target=run, name="bar-stream", daemon=True)
        self._thread.start()

    @property
    def alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive() and (time.time() - self.last_trade_at) < 90

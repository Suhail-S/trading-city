"""Brokers: a simulated one for replay/self-tests and an Alpaca paper-account one for live runs."""
from __future__ import annotations

import time as _time
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from .options import NY, SimPricer, parse_occ, pick_expiry, pick_strike, occ_symbol


@dataclass(frozen=True)
class Quote:
    bid: float
    ask: float
    ts: datetime

    @property
    def mid(self) -> float:
        return (self.bid + self.ask) / 2.0


@dataclass(frozen=True)
class Fill:
    symbol: str
    qty: int
    price: float
    ts: datetime


class Broker(Protocol):
    def resolve_contract(self, underlying: str, side: str, dte: int, price: float, now: datetime) -> str: ...
    def quote(self, symbol: str) -> Quote: ...
    def buy(self, symbol: str, qty: int) -> Fill: ...
    def sell(self, symbol: str, qty: int) -> Fill: ...
    def place_limit_sell(self, symbol: str, qty: int, price: float) -> str: ...
    def limit_status(self, order_id: str) -> Fill | None: ...   # a Fill once filled, else None
    def cancel(self, order_id: str) -> bool: ...                 # True if cancelled before filling


class SimBroker:
    """Fills at the simulated ask/bid. Call mark() with the latest underlying price before quoting."""

    def __init__(self, pricers: dict[str, SimPricer] | None = None,
                 strike_steps: dict[str, float] | None = None, default_iv: float = 0.22,
                 commission: float = 0.0):
        self.commission = commission  # dollars per contract per side, folded into the fill price
        self.pricers = pricers or {}
        self.default_iv = default_iv
        self.strike_steps = strike_steps or {}
        self._marks: dict[str, tuple[float, datetime]] = {}

    def _pricer(self, underlying: str) -> SimPricer:
        if underlying not in self.pricers:
            self.pricers[underlying] = SimPricer(iv=self.default_iv)
        return self.pricers[underlying]

    def mark(self, underlying: str, price: float, now: datetime) -> None:
        self._marks[underlying] = (price, now)

    def resolve_contract(self, underlying: str, side: str, dte: int, price: float, now: datetime) -> str:
        step = self.strike_steps.get(underlying, 1.0)
        return occ_symbol(underlying, pick_expiry(now, dte), side, pick_strike(price, step))

    def quote(self, symbol: str) -> Quote:
        root, *_ = parse_occ(symbol)
        price, now = self._marks[root]
        bid, ask = self._pricer(root).quote(symbol, price, now)
        return Quote(bid, ask, now)

    def buy(self, symbol: str, qty: int) -> Fill:
        q = self.quote(symbol)
        return Fill(symbol, qty, round(q.ask + self.commission / 100.0, 4), q.ts)

    def sell(self, symbol: str, qty: int) -> Fill:
        q = self.quote(symbol)
        return Fill(symbol, qty, round(max(0.0, q.bid - self.commission / 100.0), 4), q.ts)

    # resting limit sells: filled as soon as the simulated bid reaches the price (a touch fills)
    def place_limit_sell(self, symbol: str, qty: int, price: float) -> str:
        oid = f"sim-{len(getattr(self, '_limits', {})) + 1}"
        self._limits = getattr(self, "_limits", {})
        self._limits[oid] = (symbol, qty, price)
        return oid

    def limit_status(self, order_id: str) -> Fill | None:
        symbol, qty, price = self._limits[order_id]
        q = self.quote(symbol)
        if q.bid >= price:
            return Fill(symbol, qty, round(price - self.commission / 100.0, 4), q.ts)
        return None

    def cancel(self, order_id: str) -> bool:
        return self._limits.pop(order_id, None) is not None


class AlpacaBroker:
    """Alpaca paper account. Needs ALPACA_API_KEY / ALPACA_SECRET_KEY with options trading enabled
    on the paper account (Level 2 is enough for long calls/puts)."""

    def __init__(self, api_key: str, secret_key: str, paper: bool = True, option_feed: str = "indicative"):
        from alpaca.data.historical.option import OptionHistoricalDataClient
        from alpaca.trading.client import TradingClient

        self.trading = TradingClient(api_key, secret_key, paper=paper)
        self.option_data = OptionHistoricalDataClient(api_key, secret_key)
        self.option_feed = option_feed

    def resolve_contract(self, underlying: str, side: str, dte: int, price: float, now: datetime) -> str:
        from alpaca.trading.enums import AssetStatus, ContractType
        from alpaca.trading.requests import GetOptionContractsRequest

        expiry = pick_expiry(now, dte)
        req = GetOptionContractsRequest(
            underlying_symbols=[underlying],
            expiration_date=expiry,
            type=ContractType.CALL if side == "CALL" else ContractType.PUT,
            status=AssetStatus.ACTIVE,
            strike_price_gte=str(round(price - 3, 2)),
            strike_price_lte=str(round(price + 3, 2)),
            limit=100,
        )
        contracts = self.trading.get_option_contracts(req).option_contracts or []
        if not contracts:
            raise RuntimeError(f"no {side} contracts for {underlying} expiring {expiry}")
        best = min(contracts, key=lambda c: abs(float(c.strike_price) - price))
        return best.symbol

    def quote(self, symbol: str) -> Quote:
        from alpaca.data.enums import OptionsFeed
        from alpaca.data.requests import OptionLatestQuoteRequest

        q = self.option_data.get_option_latest_quote(
            OptionLatestQuoteRequest(symbol_or_symbols=symbol, feed=OptionsFeed(self.option_feed))
        )[symbol]
        ts = q.timestamp.astimezone(NY) if q.timestamp else datetime.now(NY)
        return Quote(float(q.bid_price), float(q.ask_price), ts)

    def _market(self, symbol: str, qty: int, side: str) -> Fill:
        from alpaca.trading.enums import OrderSide, TimeInForce
        from alpaca.trading.requests import MarketOrderRequest

        order = self.trading.submit_order(MarketOrderRequest(
            symbol=symbol, qty=qty, side=OrderSide.BUY if side == "buy" else OrderSide.SELL,
            time_in_force=TimeInForce.DAY,
        ))
        for _ in range(60):  # wait up to ~30 s for the fill
            o = self.trading.get_order_by_id(order.id)
            if o.filled_avg_price and o.filled_qty and int(float(o.filled_qty)) >= qty:
                ts = o.filled_at.astimezone(NY) if o.filled_at else datetime.now(NY)
                return Fill(symbol, qty, float(o.filled_avg_price), ts)
            if str(o.status).lower().endswith(("rejected", "canceled", "expired")):
                raise RuntimeError(f"order {order.id} {o.status}")
            _time.sleep(0.5)
        raise RuntimeError(f"order {order.id} not filled in time")

    def buy(self, symbol: str, qty: int) -> Fill:
        return self._market(symbol, qty, "buy")

    def sell(self, symbol: str, qty: int) -> Fill:
        return self._market(symbol, qty, "sell")

    def place_limit_sell(self, symbol: str, qty: int, price: float) -> str:
        from alpaca.trading.enums import OrderSide, TimeInForce
        from alpaca.trading.requests import LimitOrderRequest

        order = self.trading.submit_order(LimitOrderRequest(symbol=symbol, qty=qty, side=OrderSide.SELL,
                                                            time_in_force=TimeInForce.DAY, limit_price=round(price, 2)))
        return str(order.id)

    def limit_status(self, order_id: str) -> Fill | None:
        o = self.trading.get_order_by_id(order_id)
        if o.filled_avg_price and o.filled_qty and float(o.filled_qty) > 0 and str(o.status).lower().split(".")[-1] == "filled":  # not "partially_filled"
            ts = o.filled_at.astimezone(NY) if o.filled_at else datetime.now(NY)
            return Fill(o.symbol, int(float(o.filled_qty)), float(o.filled_avg_price), ts)
        return None

    def cancel(self, order_id: str) -> bool:
        try:
            self.trading.cancel_order_by_id(order_id)
        except Exception:
            pass
        for _ in range(20):  # wait for the cancel to settle so a market sell cannot double-sell
            o = self.trading.get_order_by_id(order_id)
            st = str(o.status).lower()
            if st.endswith("canceled") or st.endswith("expired") or st.endswith("rejected"):
                return True
            if st.split(".")[-1] == "filled":
                return False
            _time.sleep(0.25)
        return False

    def cancel_all_open_orders(self) -> int:
        try:
            return len(self.trading.cancel_orders() or [])
        except Exception:
            return 0

    def open_option_positions(self) -> list[tuple[str, int]]:
        """(symbol, qty) of every open option position in the account."""
        out = []
        for p in self.trading.get_all_positions():
            if str(getattr(p, "asset_class", "")).lower().endswith("option"):
                out.append((p.symbol, int(float(p.qty))))
        return out

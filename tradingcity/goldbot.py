"""The Telegram signal follower: reads a signal channel, paper-trades each call, keeps its own ledger.

Separate from the city's options bots on purpose: its own state dir (data/telegram/), its own totals,
its own building. Nothing it does touches the vault.

    TG_API_ID=... TG_API_HASH=... TG_CHANNEL=somechannel python -m tradingcity.goldbot live
    python -m tradingcity.goldbot replay path/to/messages.txt      # feed saved messages through the same logic

Any instrument the channel calls is followed (instruments.py: gold, silver, BTC, ETH, the majors, oil,
the big indices). A call that names no instrument is gold. One position per instrument at a time: a new
gold call closes the open gold call, a BTC call runs beside it. Updates ("move sl", "TP done") apply to
the call they reply to, else to the instrument they name, else to the latest open call.

Paper fills: prices from IG (same API on demo and live) when IG keys are set, else OANDA practice, else
Yahoo. Position per call sized in the instrument's units ("size BTCUSD 0.5"), stop and first target as
posted, stop moves applied when the channel says so, "TP DONE"/"close" closes at market. Slippage: we
enter at the price when the message arrived, not the posted price, and record both.

Restarts: open calls live in state.json and are picked up at once; totals are recomputed from the ledger;
channel messages posted while the bot was down are fetched and the recent ones applied.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import messages as M
from . import reviewer
from .instruments import DEFAULT, INSTRUMENTS, info, pips as to_pips, usd
from .signals_tg import Signal, parse

DIR = Path(os.environ.get("TG_DIR", "data/telegram"))
LOT_OZ = float(os.environ.get("TG_LOT_OZ", "1"))        # default gold size: 0.01 lot = 1 troy ounce
BAND_PCT = os.environ.get("TG_BAND_PCT")                 # optional: one band (percent) for every instrument instead of instruments.py's
SIGNAL_VALID_MIN = int(os.environ.get("TG_SIGNAL_VALID_MIN", "20"))   # minutes a signal from Claude can still be taken
REVIEW_WAIT = int(os.environ.get("TG_REVIEW_WAIT", "180"))   # seconds the reviewer waits for a call's stop to be posted before judging it without
CATCH_UP_MIN = int(os.environ.get("TG_CATCH_UP_MIN", "30"))
PENDING_PIPS = int(os.environ.get("TG_PENDING_PIPS", "20"))   # a call without NOW whose level is this far on the better side of the price waits for it
ENTER_RR = float(os.environ.get("TG_ENTER_RR", "1.0"))      # a call past its level is taken at once while target distance >= this x stop distance from the live price
PENDING_HOURS = int(os.environ.get("TG_PENDING_HOURS", "12"))  # a pending call that the price never reaches is dropped after this long
REACTION_MAX_AGE = 6 * 3600                               # a reaction on a message older than this is a phone syncing old reactions, not an order   # on startup, act on missed channel messages this recent; older ones are only recorded
DUBAI = ZoneInfo("Asia/Dubai")


def log(msg):
    print(f"{datetime.now(DUBAI):%Y-%m-%d %H:%M:%S}  {msg}", flush=True)


def label(symbol: str) -> str:
    return f"{info(symbol).get('emoji', '')} {symbol}".strip()


# ---------- prices ----------
class YahooPrices:
    """Free, roughly a minute behind: the front-month future for gold/silver/oil, spot for crypto and FX, the cash index."""

    def __init__(self):
        self._last = {}

    def price(self, symbol: str = DEFAULT) -> float | None:
        ticker = info(symbol).get("yahoo")
        if not ticker:
            return None
        at, px = self._last.get(symbol, (0.0, None))
        if time.time() - at < 15:
            return px
        try:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?interval=1m&range=1d"
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            d = json.load(urllib.request.urlopen(req, timeout=8))["chart"]["result"][0]
            px = d["meta"].get("regularMarketPrice") or [c for c in d["indicators"]["quote"][0]["close"] if c][-1]
            self._last[symbol] = (time.time(), float(px))
        except Exception as e:
            log(f"price {symbol}: {e}")
        return self._last.get(symbol, (0.0, None))[1]


class OandaPrices:
    """OANDA practice account: real bid/ask for the instruments it lists."""

    def __init__(self, token: str, account: str):
        self.token, self.account = token, account
        self._last = {}

    def price(self, symbol: str = DEFAULT) -> float | None:
        inst = info(symbol).get("oanda")
        if not inst:
            return None
        at, px = self._last.get(symbol, (0.0, None))
        if time.time() - at < 2:
            return px
        try:
            req = urllib.request.Request(f"https://api-fxpractice.oanda.com/v3/accounts/{self.account}/pricing?instruments={inst}",
                                         headers={"Authorization": f"Bearer {self.token}"})
            p = json.load(urllib.request.urlopen(req, timeout=8))["prices"][0]
            self._last[symbol] = (time.time(), (float(p["bids"][0]["price"]) + float(p["asks"][0]["price"])) / 2)
        except Exception as e:
            log(f"oanda price {symbol}: {e}")
        return self._last.get(symbol, (0.0, None))[1]


class IGBroker:
    """IG (DFSA-regulated in Dubai): same API on demo and live, so the test setup is the live setup.
    Prices from each instrument's CFD market; paper orders can also be placed for real on the demo account
    (IG_PLACE_ORDERS=1, or "mirror on") so IG's own statement becomes a second ledger.
    Epics: IG_EPIC_<SYMBOL> env, else instruments.py's list, else IG's market search."""

    def __init__(self, api_key: str, username: str, password: str, acc_type: str = "DEMO", acc_number: str | None = None):
        from trading_ig import IGService
        self.ig = IGService(username, password, api_key, acc_type.lower(), acc_number=acc_number or None, use_rate_limiter=True)
        self.ig.create_session()
        self.place = os.environ.get("IG_PLACE_ORDERS", "0") == "1"
        self.last_error = None
        self.markets: dict[str, dict | None] = {}
        self._miss: dict[str, float] = {}
        self._last = {}
        self.reference = None        # optional price(symbol) from another feed, used once per market to confirm IG's quote scale
        m = self.market(DEFAULT)
        if m:
            log(f"IG {acc_type} connected · gold epic {m['epic']} · 1 contract = {m['contract']:g} oz · min size {m['min_size']:g} contracts "
                f"({m['min_size'] * m['contract']:g} oz) · min stop {m['min_stop']:g} · placing real demo orders: {self.place}")
        else:
            log(f"IG {acc_type} connected · gold market not found (set IG_GOLD_EPIC) · placing real demo orders: {self.place}")

    # --- markets ---
    def _load(self, epic: str, symbol: str) -> dict | None:
        m = self.ig.fetch_market_by_epic(epic)
        rules = m["dealingRules"] if isinstance(m, dict) else m.dealingRules
        inst = m["instrument"] if isinstance(m, dict) else m.instrument
        snap = m["snapshot"] if isinstance(m, dict) else m.snapshot
        ms = rules.get("minDealSize"); min_size = float(ms["value"] if isinstance(ms, dict) else ms or 0.1)
        d = rules["minNormalStopOrLimitDistance"]; min_stop = float(d["value"]) if isinstance(d, dict) else float(d)
        scale = float(os.environ.get(f"IG_SCALE_{symbol}") or info(symbol).get("ig_scale") or 1)
        mid = (float(snap["bid"]) + float(snap["offer"])) / 2 / scale if snap.get("bid") and snap.get("offer") else None
        if isinstance(d, dict) and d.get("unit") == "PERCENTAGE" and mid:
            min_stop = mid * min_stop / 100          # already in price units
        else:
            min_stop = min_stop / scale              # IG points -> price units
        return {"epic": epic, "name": inst.get("name", epic), "contract": float(inst.get("contractSize") or 1), "min_size": min_size, "min_stop": min_stop,
                "scale": scale, "dp": int(snap.get("decimalPlacesFactor") or 2), "checked": False}

    def market(self, symbol: str) -> dict | None:
        if symbol in self.markets:
            m = self.markets[symbol]
            if m is not None or time.time() - self._miss.get(symbol, 0) < 300:   # a failed lookup is retried after 5 min (IG rate limits)
                return m
        env = os.environ.get(f"IG_EPIC_{symbol}") or (os.environ.get("IG_GOLD_EPIC") if symbol == DEFAULT else None)
        tried = []
        for epic in [env] + list(info(symbol).get("ig", [])):
            if not epic or epic in tried:
                continue
            tried.append(epic)
            try:
                self.markets[symbol] = self._load(epic, symbol); return self.markets[symbol]
            except Exception as e:
                log(f"ig epic {epic} for {symbol}: {e}")
        try:                                               # last resort: ask IG
            r = self.ig.search_markets(info(symbol).get("search") or symbol)
            rows = r.to_dict("records") if hasattr(r, "to_dict") else (r.get("markets", []) if isinstance(r, dict) else r)
            rows = [x for x in rows if x.get("epic") and str(x.get("instrumentType", "")).upper() not in ("OPT_COMMODITIES", "OPT_CURRENCIES", "OPT_INDICES", "OPT_SHARES", "BINARY", "KNOCKOUTS_COMMODITIES", "KNOCKOUTS_CURRENCIES", "KNOCKOUTS_INDICES")]
            rows.sort(key=lambda x: (not any(k in x["epic"] for k in (".CFD.", "CFDGC", "CFDSI", ".IFD.", ".UNC.", ".USS.")), x["epic"]))
            for x in rows[:5]:
                try:
                    self.markets[symbol] = self._load(x["epic"], symbol); log(f"ig: {symbol} -> {x['epic']} ({x.get('instrumentName')}) via search"); return self.markets[symbol]
                except Exception as e:
                    log(f"ig epic {x['epic']} for {symbol}: {e}")
        except Exception as e:
            log(f"ig search {symbol}: {e}")
        log(f"ig: no market for {symbol} (retrying in 5 min) · set IG_EPIC_{symbol}=<epic> to pin one")
        self.markets[symbol] = None; self._miss[symbol] = time.time()
        return None

    def contracts(self, symbol: str, units: float) -> float:
        """Paper size in the instrument's units -> IG contracts, never below IG's minimum."""
        m = self.market(symbol) or {"contract": 1.0, "min_size": 0.1}
        return max(m["min_size"], round(units / m["contract"], 2))

    def min_stop(self, symbol: str) -> float:
        m = self.market(symbol); return m["min_stop"] if m else 1.0

    def balance(self) -> dict | None:
        if time.time() - getattr(self, "_bal_at", 0) < 20 and getattr(self, "_bal", None):
            return self._bal
        try:
            a = self.ig.fetch_accounts()
            rows = a.to_dict("records") if hasattr(a, "to_dict") else a
            acc = next((r for r in rows if r.get("preferred") or True), None)
            pos = self.ig.fetch_open_positions()
            prow = pos.to_dict("records") if hasattr(pos, "to_dict") else (pos.get("positions", []) if isinstance(pos, dict) else pos)
            self._bal_at = time.time()
            bal = acc.get("balance") if isinstance(acc.get("balance"), dict) else acc
            self._bal = {"equity": bal.get("balance"), "available": bal.get("available"), "pnl": bal.get("profitLoss"), "deposit": bal.get("deposit"),
                         "positions": [(r.get("direction"), r.get("size"), r.get("level"), r.get("instrumentName") or r.get("epic"), r.get("dealId") or (r.get("position") or {}).get("dealId")) for r in prow]}
            return self._bal
        except Exception as e:
            return {"error": str(e)}

    def deals_since(self, days: int = 30) -> list | dict:
        """IG's closed deals (its own P&L per trade) over the last `days`, oldest first; {"error": ...} when IG cannot be asked.
        IG rations history requests, so this is for an occasional check, not a loop."""
        try:
            frm = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d"); to = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
            tx = self.ig.fetch_transaction_history(trans_type="ALL_DEAL", from_date=frm, to_date=to, max_span_seconds=None, page_size=500)
            rows = tx.to_dict("records") if hasattr(tx, "to_dict") else (tx.get("transactions", []) if isinstance(tx, dict) else tx)
            out = []
            for r in rows:
                if str(r.get("transactionType")) != "DEAL":
                    continue
                pnl = float(re.sub(r"[^\d.\-]", "", str(r.get("profitAndLoss") or "0")) or 0)
                out.append({"open": str(r.get("openDateUtc") or ""), "close": str(r.get("dateUtc") or ""), "pnl": pnl, "in": float(r.get("openLevel") or 0),
                            "out": float(r.get("closeLevel") or 0), "size": float(r.get("size") or 0), "ref": str(r.get("reference") or ""), "name": str(r.get("instrumentName") or "")})
            return sorted(out, key=lambda r: r["open"])
        except Exception as e:
            return {"error": str(e)}

    def open_deals(self) -> list | None:
        """Deal ids open on IG now, or None when IG cannot be asked."""
        try:
            pos = self.ig.fetch_open_positions()
            rows = pos.to_dict("records") if hasattr(pos, "to_dict") else (pos.get("positions", []) if isinstance(pos, dict) else pos)
            return [r.get("dealId") or (r.get("position") or {}).get("dealId") for r in rows]
        except Exception as e:
            log(f"ig open positions: {e}"); return None

    def price(self, symbol: str = DEFAULT) -> float | None:
        at, px = self._last.get(symbol, (0.0, None))
        if time.time() - at < 2:
            return px
        m = self.market(symbol)
        if not m:
            return None
        try:
            r = self.ig.fetch_market_by_epic(m["epic"])
            snap = r["snapshot"] if isinstance(r, dict) else r.snapshot
            if snap.get("bid") is None or snap.get("offer") is None:     # some demo markets (BTC, GBP/USD...) carry no quote
                self._last[symbol] = (time.time(), None); return None
            raw = (float(snap["bid"]) + float(snap["offer"])) / 2
            if not m["checked"] and self.reference:
                ref = self.reference(symbol)
                fix = self.scale_fix(m["scale"], raw, ref)
                if fix:
                    log(f"ig {symbol}: quotes {raw:g} vs {ref:g} elsewhere · scale {m['scale']:g} -> {fix:g}"); m["min_stop"] *= m["scale"] / fix; m["scale"] = fix
                m["checked"] = ref is not None
            self._last[symbol] = (time.time(), raw / m["scale"])
        except Exception as e:
            log(f"ig price {symbol}: {e}")
        return self._last.get(symbol, (0.0, None))[1]

    @staticmethod
    def scale_fix(scale: float, raw: float, ref: float | None) -> float | None:
        """IG's quote divided by our scale should match the reference price; if it is off by a power of ten, return the right scale."""
        if not ref or not raw:
            return None
        ratio = raw / scale / ref
        if 0.8 < ratio < 1.25:
            return None
        import math
        k = round(math.log10(ratio))
        if abs(ratio / 10 ** k - 1) > 0.25:        # not a clean power of ten: leave it, a human has to look
            return None
        return scale * 10 ** k

    @staticmethod
    def level(m: dict, v: float | None) -> float | None:
        """A price level -> IG's points for that market."""
        return None if v is None else round(v * m["scale"], m["dp"])

    # --- orders ---
    def open(self, symbol: str, side: str, units: float, sl: float | None, tp: float | None):
        if not self.place:
            return None
        m = self.market(symbol)
        if not m:
            self.last_error = f"IG has no market for {symbol}"; return None
        try:
            size_c = self.contracts(symbol, units)
            r = self.ig.create_open_position(currency_code="USD", direction=side, epic=m["epic"], expiry="-", force_open=True, guaranteed_stop=False,
                                             level=None, limit_distance=None, limit_level=self.level(m, tp), order_type="MARKET", quote_id=None, size=size_c,
                                             stop_distance=None, stop_level=self.level(m, sl), trailing_stop=False, trailing_stop_increment=None)
            deal_id = r.get("dealId") if isinstance(r, dict) else getattr(r, "dealId", None)
            status = (r.get("dealStatus") if isinstance(r, dict) else getattr(r, "dealStatus", None)) or ""
            reason = (r.get("reason") if isinstance(r, dict) else getattr(r, "reason", None)) or ""
            if str(status).upper() == "REJECTED" or (reason and reason != "SUCCESS"):
                if "ATTACHED_ORDER" in str(reason).upper() and (sl is not None or tp is not None):   # 11/24: the stop level was refused; open bare, then set it
                    log(f"IG refused the attached stop/limit ({reason}): opening without, then setting them")
                    deal_id = self.open(symbol, side, units, None, None)
                    if deal_id:
                        self.move_stop(symbol, deal_id, sl, tp)
                    return deal_id
                self.last_error = f"IG rejected the order: {reason or status}"; log(self.last_error); return None
            self.last_error = None
            log(f"ig order: {side} {size_c:g} contracts ({size_c * m['contract']:g} {info(symbol)['unit']}) {symbol} · deal {deal_id}")
            return deal_id
        except Exception as e:
            self.last_error = f"IG order failed: {e}"; log(self.last_error); return None

    def move_stop(self, symbol: str, deal_id: str | None, sl: float | None, tp: float | None):
        if self.place and deal_id:
            m = self.market(symbol) or {"scale": 1.0, "dp": 2}
            try:
                self.ig.update_open_position(limit_level=self.level(m, tp), stop_level=self.level(m, sl), deal_id=deal_id)
            except Exception as e:
                log(f"ig update failed: {e}")

    def close(self, deal_id: str | None, symbol: str, side: str, units: float):
        if self.place and deal_id:
            try:
                self.ig.close_open_position(deal_id=deal_id, direction="SELL" if side == "BUY" else "BUY", epic=None, expiry="-", level=None,
                                            order_type="MARKET", quote_id=None, size=self.contracts(symbol, units))
            except Exception as e:
                log(f"ig close failed: {e}")


class Feed:
    """price(symbol): the main source first, the fallback when it has nothing (IG's demo carries no quote for BTC or GBP/USD)."""

    def __init__(self, main, fallback):
        self.main, self.fallback, self.used = main, fallback, set()

    def price(self, symbol: str = DEFAULT) -> float | None:
        px = self.main.price(symbol)
        if px is None:
            px = self.fallback.price(symbol)
            if px is not None and symbol not in self.used:
                self.used.add(symbol); log(f"{symbol}: no quote from {type(self.main).__name__}, using {type(self.fallback).__name__}")
        return px


IGGold, YahooGold, OandaGold = IGBroker, YahooPrices, OandaPrices   # old names


# ---------- the book ----------
class Book:
    """state["positions"] = {id: call} (id = "XAUUSD:7", several per instrument allowed); state["open"] mirrors the
    latest one for the dashboard. Totals (calls, pnl, wins, losses) are recomputed from the ledger file on every start.

    House rules on top of the channel (state["secure"], "secure 100 150" / "secure off"):
      be    once a call is this many pips ahead its stop moves to the entry
      lock  from this many pips ahead the stop keeps half of the best run, stepping every 50 pips
    Staged exit (state["split"], "split 50" / "split off"): with two targets, this percent of the call is closed at the first
    target, the stop on the rest goes to the entry and the rest runs to the second target. Ladder: once the rest is halfway
    from the first target to the second, its stop steps up to the first target. "TP1 DONE" from the channel does
    the same at the market price; "TP2 DONE", "FULL TARGET" close everything. Double (state["double"], "double on" / "double off"):
    a call with two targets is opened at twice the usual size, so each half is a full normal position and IG can split it;
    a call that gets its two targets a moment after it opened is topped up to double at the price then. On IG a half must still be at
    least IG's minimum size; below that IG closes in full at the first target and only the paper side stays in.
    A new same-side call on an instrument that already has one is opened beside it; the running call keeps its own stop and
    targets. An opposite-side call replaces. At most MAX_PER_SYMBOL calls per instrument."""

    MAX_PER_SYMBOL = 3

    def __init__(self, d: Path = DIR, notify=None, broker=None):
        self.html = False                             # True in the live bot: messages keep their Telegram markup; False gives plain text
        self._notify_cb = notify or (lambda text: None)   # called with a short text on every trade event
        self.notify_pid = None                        # the call a message being sent is about (the live bot maps its message id to it)
        self.live_context = False                     # True in the live bot: the reviewer also gets the dollar, yields and calendar from the web
        self.broker = broker                          # optional IGBroker to mirror orders into the demo account
        self.dir = d; d.mkdir(parents=True, exist_ok=True)
        self.state_path, self.ledger_path, self.msgs_path = d / "state.json", d / "ledger.jsonl", d / "messages.jsonl"
        self.state = json.loads(self.state_path.read_text()) if self.state_path.exists() else {"open": None, "calls": 0, "pnl": 0.0, "wins": 0, "losses": 0, "started": str(datetime.now(DUBAI).date()), "log": []}
        st = self.state
        st.setdefault("paused", False); st.setdefault("sizes", {}); st.setdefault("prices", {})
        st.setdefault("seq", 0); st.setdefault("secure", {"be": 100, "lock": 150}); st.setdefault("split", 50); st.setdefault("double", True)
        st.setdefault("pending", {}); st.setdefault("reacted", []); st.setdefault("sent_ts", {})
        if "positions" not in st:                     # old single-position state
            st["positions"] = {}
            o = st.get("open")
            if o:
                o.setdefault("symbol", DEFAULT); o.setdefault("units", o.get("oz", LOT_OZ)); o.setdefault("pip", info(o["symbol"])["pip"])
                st["positions"][o["symbol"]] = o
        for k in list(st["positions"]):               # keyed by instrument until 10/28: give each call its own id
            if ":" not in k:
                o = st["positions"].pop(k); st["seq"] += 1; o["id"] = f"{o.get('symbol', k)}:{st['seq']}"; st["positions"][o["id"]] = o
        if "oz" in st and DEFAULT not in st["sizes"]:
            st["sizes"][DEFAULT] = float(st["oz"])
        st["oz"] = self.size(DEFAULT)
        self.recount()
        self._sync_open()

    # --- sizes & totals ---
    def size(self, symbol: str) -> float:
        s = self.state["sizes"].get(symbol)
        return float(s) if s else (LOT_OZ if symbol == DEFAULT else float(info(symbol)["size"]))

    @property
    def oz(self) -> float:
        return self.size(DEFAULT)

    def ledger(self) -> list[dict]:
        return [json.loads(l) for l in self.ledger_path.read_text().splitlines() if l.strip()] if self.ledger_path.exists() else []

    def recount(self, quiet: bool = False):
        """The ledger is the truth; the running totals in state.json are a cache of it. A staged exit's rows share an id and
        score as one call on their total."""
        rows = [r for r in self.ledger() if not r.get("not_counted")]; st = self.state   # a call IG refused is in the file, flagged, but never scored
        per_call = {}                                  # rows of a staged exit share an id: score the call once, on its total
        for i, r in enumerate(rows):
            per_call[r.get("id") or f"row{i}"] = per_call.get(r.get("id") or f"row{i}", 0.0) + r["pnl"]
        new = {"calls": len(per_call) + sum(1 for o in st["positions"].values() if not o.get("not_counted")), "pnl": round(sum(r["pnl"] for r in rows), 2),
               "wins": sum(1 for v in per_call.values() if v > 0), "losses": sum(1 for v in per_call.values() if v <= 0)}
        old = {k: st.get(k) for k in new}
        if old != new:
            st.update(new)
            if not quiet:
                self.note(f"totals recomputed from the ledger: {old['calls']} calls {old['pnl']:+.2f} ✅{old['wins']}/❌{old['losses']} -> {new['calls']} calls {new['pnl']:+.2f} ✅{new['wins']}/❌{new['losses']}")

    def _sync_open(self):
        ps = self.state["positions"]
        self.state["open"] = max(ps.values(), key=lambda p: p.get("opened") or "") if ps else None

    def open_for(self, symbol: str) -> list[dict]:
        """The open calls on one instrument, oldest first."""
        return sorted((p for p in self.state["positions"].values() if p["symbol"] == symbol), key=lambda p: p.get("opened") or "")

    def pos(self, symbol: str) -> dict | None:
        """The latest open call on one instrument."""
        ps = self.open_for(symbol); return ps[-1] if ps else None

    def symbols(self) -> list[str]:
        out = []
        for p in sorted(self.state["positions"].values(), key=lambda p: p.get("opened") or ""):
            if p["symbol"] not in out: out.append(p["symbol"])
        return out

    def _latest(self) -> dict | None:
        self._sync_open(); return self.state["open"]

    @staticmethod
    def _px(prices, symbol: str) -> float | None:
        """prices: a price(symbol) callable, a {symbol: price} dict, or one number (tests, replay)."""
        if prices is None:
            return None
        if callable(prices):
            try:
                return prices(symbol)
            except Exception as e:
                log(f"price {symbol}: {e}"); return None
        if isinstance(prices, dict):
            return prices.get(symbol)
        return float(prices)

    def _target(self, sig) -> dict | None:
        """Which open call an update is about: the call it replies to, else the instrument it names, else the latest."""
        ps = self.state["positions"]
        if sig.reply_to:
            for p in ps.values():
                if p.get("msg_id") == sig.reply_to:
                    return p
            if any(r.get("msg_id") == sig.reply_to for r in self.ledger()):   # a reply to a call already closed: not about anything open
                return None
        if sig.symbol:
            return self.pos(sig.symbol)      # names an instrument we do not hold -> nothing
        return self._latest()

    @staticmethod
    def expand(v: float | None, price: float | None) -> float | None:
        """Shorthand levels: the channel writes 17 for 4017 and 21 for 4021 when gold is around 4016. A number far smaller
        than the price is taken as its last digits and completed to the candidate nearest the live price."""
        if v is None or price is None or v <= 0 or v >= price / 10:
            return v
        digits = max(2, len(str(int(v))))          # "05" arrives as 5: shorthand is at least the last two digits
        mod = 10 ** digits
        base = price - price % mod
        return min((base - mod + v, base + v, base + mod + v), key=lambda c: abs(c - price))

    def split_pct(self) -> int:
        return int(self.state.get("split") or 0)

    def doubles(self, n_targets: int) -> bool:
        """Two targets and the staged exit on: trade twice the usual size, so half out leaves a normal position."""
        return bool(self.state.get("double", True)) and bool(self.split_pct()) and n_targets > 1

    def _deals(self, o: dict) -> list:
        """The IG deals behind a call: one, or two after a top-up."""
        return [d for d in (o.get("deal_ids") or [o.get("deal_id")]) if d]

    def _ig_move(self, o: dict, sl, tp):
        if self.broker:
            for d in self._deals(o):
                self.broker.move_stop(o["symbol"], d, sl, tp)

    def _ig_close(self, o: dict, units: float):
        """Close `units` of a call on IG: the latest deal first, whole deals where they fit, a partial close on the last."""
        if not self.broker:
            return
        left = units; sizes = o.setdefault("deal_units", {})
        for d in reversed(self._deals(o)):
            if left <= 1e-9:
                break
            have = sizes.get(d, o["units"]); take = min(have, left)
            self.broker.close(d, o["symbol"], o["side"], take)
            left = round(left - take, 6); sizes[d] = round(have - take, 6)
            if sizes[d] <= 1e-9:
                ids = [x for x in self._deals(o) if x != d]
                o["deal_ids"] = ids; o["deal_id"] = ids[0] if ids else None; sizes.pop(d, None)

    def _top_up(self, o: dict, price: float | None) -> str | None:
        """A call that opened at normal size and now has two targets: add the same size again at the current price, so the half
        that closes at the first target and the half that runs are each a normal position. Returns a line for the message."""
        if price is None or o.get("doubled") or o.get("half_done") or o.get("test") or not self.doubles(len(o["tps"])):
            return None
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(o["opened"])).total_seconds() if o.get("opened") else 1e9
        if age > 20 * 60:
            return None                                 # targets arriving long after the entry are a change of plan, not the same call
        sym = o["symbol"]; extra = self.size(sym); old = o["units"]
        o["fill"] = round((o["fill"] * old + price * extra) / (old + extra), 5)
        o["units"] = o["oz"] = round(old + extra, 6); o["doubled"] = True
        if self.broker:
            ids = self._deals(o)
            d2 = self.broker.open(sym, o["side"], extra, o["sl"], self._ig_tp(o))
            if d2:
                o["deal_units"] = {**{d: round(old / max(len(ids), 1), 6) for d in ids}, d2: extra}
                o["deal_ids"] = ids + [d2]; o["deal_id"] = o["deal_ids"][0]
        self.note(f"{sym} size {old:g} -> {o['units']:g} {info(sym)['unit']}: two targets, avg entry {o['fill']:g}")
        return f"size {old:g} → {o['units']:g} {info(sym)['unit']}: two targets, half closes at the first · average entry {o['fill']:g}"

    def can_split_on_ig(self, o: dict) -> bool:
        """IG can take half only if half is still at least IG's minimum deal size."""
        if not self.broker or not o.get("deal_id"):
            return True
        m = self.broker.market(o["symbol"])
        if not m:
            return False
        return o["units"] * self.split_pct() / 100 / m["contract"] >= m["min_size"] - 1e-9

    def _ig_tp(self, o: dict):
        """The limit IG should hold: the second target when we will take half at the first ourselves, else the first."""
        if not o["tps"]:
            return None
        if len(o["tps"]) > 1 and self.split_pct() and not o.get("half_done") and self.can_split_on_ig(o):
            return o["tps"][1]
        return o["tps"][0]

    def _band(self, symbol: str) -> float:
        return float(BAND_PCT) if BAND_PCT else float(info(symbol)["band"])

    def sanity(self, sig, price: float | None, symbol: str) -> str | None:
        """Why an entry call cannot be traded as this instrument, or None when it looks right."""
        if sig.sl and (sig.sl < sig.entry) != (sig.side == "BUY"):
            return f"stop {sig.sl:g} is on the profit side of a {sig.side} at {sig.entry:g}"
        if price is None:
            return None
        band = price * self._band(symbol) / 100
        off = [v for v in (sig.entry, sig.sl) if v and abs(v - price) > band]
        if off:
            return f"levels {', '.join(f'{v:g}' for v in off)} are nowhere near {symbol} at {price:g}"
        return None

    # ---------- the reviewer ----------
    def review_enabled(self) -> bool:
        return bool(self.state.get("review", True)) and reviewer.api_key(self.dir) is not None

    def review(self, o: dict, prices) -> str | None:
        """Ask Claude for a second opinion on an open call; store it on the call and in reviews.jsonl. Blocking (10-30 s)."""
        key = reviewer.api_key(self.dir)
        if not key:
            return None
        ctx = reviewer.build_context(o, self._px(prices, o["symbol"]), self.ledger(), self.broker, live=self.live_context, data_dir=self.dir)
        v = reviewer.ask(ctx, key)
        o["review"] = {k: v.get(k) for k in ("verdict", "confidence", "reason", "risks", "better_stop", "better_target", "model")}
        o["review"]["partial"] = o["sl"] is None          # judged before the stop was posted: reviewed again when it arrives
        reviewer.record(self.dir, o, v, ctx)
        self.note(f"{o['symbol']} reviewer {v['verdict']} {v['confidence']}% · {v['reason'][:70]}")
        return self._out(reviewer.format_verdict(o, v))                # the live bot sends it with the call's id

    # ---------- signals asked of Claude ----------
    def propose(self, symbol: str, prices) -> tuple:
        """Ask Claude for a call of its own on `symbol`. Nothing is opened: returns (proposal id, message). Blocking (20-60 s)."""
        key = reviewer.api_key(self.dir)
        if not key:
            return None, "no key: put it in ANTHROPIC_API_KEY or data/telegram/anthropic.key"
        price = self._px(prices, symbol)
        if price is None:
            return None, f"no price for {symbol}"
        open_calls = [{"tag": M.tag(o), "side": o["side"], "entry": o["fill"], "stop": o["sl"], "targets": o["tps"], "from": o.get("source", "channel")} for o in self.open_for(symbol)]
        news = reviewer.news_digest(symbol, key) if self.live_context else ""
        ctx = reviewer.signal_context(symbol, price, self.ledger(), self.broker, live=self.live_context, data_dir=self.dir, open_calls=open_calls, news=news)
        v = reviewer.propose(ctx, key)
        self.state["seq"] += 1; pid = f"prop:{self.state['seq']}"
        p = {"id": pid, "symbol": symbol, "action": v["action"], "side": {"buy": "BUY", "sell": "SELL"}.get(v["action"]), "entry": v.get("entry"), "stop": v.get("stop"),
             "tps": [x for x in (v.get("target1"), v.get("target2")) if x], "confidence": v.get("confidence", 0), "reason": v.get("reason", ""), "risks": v.get("risks", []),
             "ts": datetime.now(timezone.utc).isoformat(), "price": price, "status": "pending" if v["action"] in ("buy", "sell") else "wait", "model": v.get("model"),
             "tokens": [v.get("tokens_in"), v.get("tokens_out")], "news": news[:600]}
        if p["status"] == "pending" and (p["entry"] is None or p["stop"] is None or not p["tps"]):
            p["status"] = "wait"; p["action"] = "wait"; p["reason"] = (p["reason"] + " (the proposal came without complete levels, so it is not tradable)").strip()
        props = self.state.setdefault("proposals", {}); props[pid] = p
        for k in list(props)[:-30]:
            del props[k]
        with (self.dir / "proposals.jsonl").open("a") as f:
            f.write(json.dumps(p) + "\n")
        warn = ""
        opposite = [o for o in self.open_for(symbol) if p["side"] and o["side"] != p["side"]]
        if opposite:
            warn = "taking it closes the open " + ", ".join(f"{o['side']} {M.tag(o)}" for o in opposite) + " (an opposite call replaces)"
        self.note(f"{symbol} Claude signal: {p['action']} {p['confidence']}% · {p['reason'][:70]}"); self.save()
        return pid, self._out(M.proposal(p, price, SIGNAL_VALID_MIN, warn))

    def take_proposal(self, pid: str, prices) -> str:
        """The owner said go: open Claude's proposal at the market, through the same book as any call."""
        p = self.state.get("proposals", {}).get(pid)
        if not p:
            return "that signal is no longer on record · send signal for a fresh one"
        if p["status"] != "pending":
            return {"wait": "that answer was 'wait': there is nothing to take"}.get(p["status"], f"that signal was already {p['status']}")
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(p["ts"])).total_seconds() / 60
        if age > SIGNAL_VALID_MIN:
            p["status"] = "expired"; self.save(); return f"that signal is {age:.0f} min old and has expired · send signal for a fresh one"
        sym = p["symbol"]; price = self._px(prices, sym)
        if price is None:
            return f"no price for {sym}"
        buy = p["side"] == "BUY"; risk = abs(p["entry"] - p["stop"])
        ran = (price - p["entry"]) if buy else (p["entry"] - price)             # + = price already moved in the trade's direction
        if risk and ran > 0.5 * risk:
            p["status"] = "expired"; self.save(); return f"price has already run {to_pips(sym, ran):.0f} pips past the entry {p['entry']:g}: taking it now would be chasing · send signal for a fresh one"
        if risk and ran < -0.5 * risk:
            p["status"] = "expired"; self.save(); return f"price is {to_pips(sym, -ran):.0f} pips the wrong side of the entry {p['entry']:g}, halfway to the stop · send signal for a fresh one"
        sig = Signal("entry", p["side"], p["entry"], p["stop"], list(p["tps"]), text=f"Claude signal {p['confidence']}%: {p['reason']}"[:200], ts=datetime.now(timezone.utc).isoformat(), symbol=sym)
        sig.source = "claude"
        before = set(self.state["positions"])
        self.on_signal(sig, prices)
        new = [k for k in self.state["positions"] if k not in before]
        if not new:
            return "the signal was not taken (see the message above)"
        p["status"] = "taken"; p["position"] = new[0]; self.save()
        return f"🤖 taken: {p['side']} {sym} {M.tag(self.state['positions'][new[0]])}"

    def drop_proposal(self, pid: str) -> str:
        p = self.state.get("proposals", {}).get(pid)
        if not p or p["status"] != "pending":
            return "nothing to drop"
        p["status"] = "dropped"; self.save()
        return f"dropped the {p['side']} {p['symbol']} signal"

    # ---------- commands from the owner (plain messages to the bot account) ----------
    def _out(self, m):
        return m if self.html else M.plain(m)

    def notify(self, m, pid: str | None = None):
        self.notify_pid = pid
        try:
            self._notify_cb(self._out(m))
        finally:
            self.notify_pid = None

    # --- which call a message or a tag means ---
    def remember_message(self, msg_id: int, pid: str):
        """A message we sent about a call: replying or reacting to it later acts on that call."""
        mm = self.state.setdefault("msgmap", {}); mm[str(msg_id)] = pid
        for k in list(mm)[:-400]:
            del mm[k]
        self.remember_sent(msg_id)

    def remember_sent(self, msg_id: int):
        ts = self.state.setdefault("sent_ts", {}); ts[str(msg_id)] = datetime.now(timezone.utc).isoformat()
        for k in list(ts)[:-500]:
            del ts[k]

    def message_age(self, msg_id) -> float | None:
        """Seconds since we sent that message, or None when it is not one we remember sending."""
        t = self.state.get("sent_ts", {}).get(str(msg_id))
        return (datetime.now(timezone.utc) - datetime.fromisoformat(t)).total_seconds() if t else None

    def reacted_once(self, msg_id, emo: str) -> bool:
        """True the first time this reaction is seen on this message; False on every replay (a phone opening the chat replays
        every old reaction, as on 11/24)."""
        key = f"{msg_id}:{emo}"; done = self.state.setdefault("reacted", [])
        if key in done:
            return False
        done.append(key); self.state["reacted"] = done[-500:]; self.save()
        return True

    def pid_for_message(self, msg_id) -> str | None:
        return self.state.get("msgmap", {}).get(str(msg_id)) if msg_id else None

    def by_tag(self, tag: str) -> dict | None:
        """'#14' -> the open call XAUUSD:14."""
        n = tag.lstrip("#")
        return next((o for pid, o in self.state["positions"].items() if pid.rsplit(":", 1)[-1] == n), None)

    def pending_by_tag(self, tag: str) -> dict | None:
        n = tag.lstrip("#")
        return next((o for pid, o in self.state.get("pending", {}).items() if pid.rsplit(":", 1)[-1] == n), None)

    # --- pending calls: a zone or a "pending" call waits for the price to come to its level ---
    def _waits(self, sig, price: float, symbol: str) -> bool:
        """A SELL posted above the price (or a BUY below it) is a limit order, not a market one: wait for the level. A call that
        says NOW never waits; one that says "pending" waits from any distance; any other from PENDING_PIPS away, unless there is
        still more to win than to lose from the live price: then it is taken at once (11/25: "sell from 3483, stop 3490, target
        3467" with gold at 3479 waited, and the price went straight to the target). "wait on" brings back always waiting."""
        if sig.now or price is None or sig.entry is None:
            return False
        sell = sig.side == "SELL"; pip = info(symbol)["pip"]
        ahead = (sig.entry - price) if sell else (price - sig.entry)
        if sig.pending:
            return ahead > 0
        if ahead <= PENDING_PIPS * pip:
            return False
        tp = sig.tps[0] if sig.tps else None
        if self.state.get("wait") or sig.sl is None or tp is None:       # no stop or target to measure with: wait, as on 11/20
            return True
        win = (price - tp) if sell else (tp - price); lose = (sig.sl - price) if sell else (price - sig.sl)
        if lose <= 0 or win < lose * ENTER_RR:                           # most of the move is gone (11/24: target 1 dollar away): wait
            return True
        sig.past = (ahead / pip, win / pip, lose / pip)
        return False

    def _add_pending(self, sig, symbol: str, price: float, good: list) -> dict:
        pend = self.state.setdefault("pending", {})
        for pid, r in list(pend.items()):             # the same call again (its stop or targets added): update it; an opposite one replaces it
            if r["symbol"] != symbol:
                continue
            same = r["side"] == sig.side and abs(r["posted"] - sig.entry) <= price * 0.002
            if same:
                changed = []
                if sig.sl and sig.sl != r.get("sl"): changed.append(f"stop {r.get('sl') or '—'} → {sig.sl:g}"); r["sl"] = sig.sl
                if good and good != r.get("tps"): changed.append(f"targets {r.get('tps') or '—'} → {good}"); r["tps"] = good
                if sig.msg_id is not None and sig.msg_id not in r["msg_ids"]: r["msg_ids"].append(sig.msg_id)
                self.mark_taken(sig.msg_id)
                self.note(f"{symbol} pending {M.tag(r)} restated" + (": " + ", ".join(changed) if changed else ""))
                self.notify(M.pending(r, price, changed or None), r["id"]); self.save(); return r
            self._cancel_pending(pid, "a new call replaced it")
        self.state["seq"] += 1
        r = {"id": f"{symbol}:{self.state['seq']}", "symbol": symbol, "side": sig.side, "posted": sig.entry, "far": sig.far, "sl": sig.sl, "tps": good,
             "text": sig.text[:200], "msg_id": sig.msg_id, "msg_ids": [sig.msg_id] if sig.msg_id is not None else [], "ts": sig.ts,
             "created": datetime.now(timezone.utc).isoformat(), "source": getattr(sig, "source", None) or "channel", "price_then": price}
        pend[r["id"]] = r; self.mark_taken(sig.msg_id)
        self.note(f"{sig.side} {symbol} pending at {sig.entry:g} (price {price:g}) · sl {sig.sl} · tp {good}")
        self.notify(M.pending(r, price), r["id"]); self.save()
        return r

    def _cancel_pending(self, pid: str, why: str):
        r = self.state.get("pending", {}).pop(pid, None)
        if r:
            self.note(f"{r['symbol']} pending {M.tag(r)} dropped: {why}")
            self.notify(M.pending_dropped(r, why), pid)
        return r

    def pending_for(self, symbol: str | None) -> dict | None:
        pend = self.state.get("pending", {})
        rs = [r for r in pend.values() if symbol is None or r["symbol"] == symbol]
        return rs[-1] if rs else None

    def _activate(self, r: dict, price: float):
        """The price reached a pending call's level: in at the market now, under the id it was announced with."""
        from .signals_tg import Signal
        self.state["pending"].pop(r["id"], None)
        sig = Signal("entry", r["side"], r["posted"], r.get("sl"), list(r.get("tps") or []), text=r.get("text", ""), msg_id=r.get("msg_id"),
                     ts=datetime.now(timezone.utc).isoformat(), symbol=r["symbol"], now=True)
        sig.pid = r["id"]; sig.activated = True; sig.source = r.get("source")
        self.note(f"{r['symbol']} pending {M.tag(r)} reached {r['posted']:g}: opening")
        self.on_signal(sig, {r["symbol"]: price})
        o = self.state["positions"].get(r["id"])
        if o:
            o["msg_ids"] = sorted(set(o.get("msg_ids", []) + r.get("msg_ids", []))); o["waited_from"] = r.get("created")

    def position_for_msg(self, msg_id) -> dict | None:
        """The open call a channel message opened or was merged into."""
        return next((o for o in self.state["positions"].values() if msg_id is not None and (o.get("msg_id") == msg_id or msg_id in o.get("msg_ids", []))), None)

    def mark_taken(self, msg_id):
        if msg_id is not None:
            self.state["taken"] = (self.state.get("taken", []) + [msg_id])[-300:]

    def edit_is_new_call(self, sig) -> bool:
        """An edited channel message is a call to take only if it was never traded and what it says has changed. On 11/05 an
        edit event replayed after a restart re-opened a call whose message had been merged into a running one."""
        if sig.msg_id in self.state.get("taken", []) or self.position_for_msg(sig.msg_id) or any(r.get("msg_id") == sig.msg_id for r in self.ledger()):
            return False
        return self.is_new_version(sig)

    def command(self, text: str, prices, pid: str | None = None) -> str:
        return self._out(self._command(text, prices, pid))

    def _command(self, text: str, prices, pid: str | None = None) -> str:
        cmd, *args = text.strip().lower().split()
        if cmd in ("go", "take", "yes", "start", "ok", "no", "skip", "drop") and not args:
            prop = pid if (pid or "").startswith("prop:") else next((k for k, v in reversed(list(self.state.get("proposals", {}).items())) if v["status"] == "pending"), None)
            if not prop:
                return "no signal is waiting · send signal to ask Claude for one"
            return self.take_proposal(prop, prices) if cmd in ("go", "take", "yes", "start", "ok") else self.drop_proposal(prop)
        if (pid or "").startswith("prop:"):
            pid = None                                # any other command in reply to a signal message is an ordinary command
        one = None                                    # the single call this command is aimed at: a reply's call, or a #tag
        if pid is not None:
            one = self.state["positions"].get(pid)
            if one is None and cmd in ("close", "sl", "tp", "be", "status", "s") and not self.pending_by_tag("#" + pid.rsplit(":", 1)[-1]):
                return f"that call ({'#' + pid.rsplit(':', 1)[-1]}) is already closed"
        tags = [a for a in args if a.startswith("#")]
        if tags:
            args = [a for a in args if not a.startswith("#")]
            one = self.by_tag(tags[0])
            if one is None and not (cmd in ("close", "cancel") and self.pending_by_tag(tags[0])):
                return f"no open call {tags[0]} · open: {', '.join(M.tag(o) for o in self.state['positions'].values()) or 'none'}"
        st, ps = self.state, self.state["positions"]
        gold = self._px(prices, DEFAULT)
        if cmd in ("status", "s") and one:
            return M.H(*M.position_block(one, self._px(prices, one["symbol"])))
        if cmd in ("status", "s"):
            blocks = [M.position_block(p, self._px(prices, p["symbol"])) for p in sorted(ps.values(), key=lambda p: p.get("opened") or "")]
            blocks += [M.pending_block(r, self._px(prices, r["symbol"])) for r in st.get("pending", {}).values()]
            sizes = " · ".join(f"{s} {self.size(s):g} {info(s)['unit']}" for s in [DEFAULT] + [s for s in st["sizes"] if s != DEFAULT])
            return M.status(gold, blocks, st, sizes, bool(self.broker and self.broker.place), self.review_enabled())
        if cmd in ("bal", "balance"):
            if not self.broker: return "no IG connection"
            b = self.broker.balance()
            if not b or b.get("error"): return f"⚠️ IG: {b.get('error') if b else 'no answer'}"
            return M.balance(float(b["equity"] or 0), float(b["pnl"] or 0), float(b["available"] or 0), float(b["deposit"] or 0), b["positions"])
        if cmd == "reconcile":
            if not self.broker: return "no IG connection"
            try:
                days = int(args[0]) if args else 30
            except ValueError:
                return "usage: reconcile · reconcile 7"
            return self.reconcile(days)
        if cmd in ("ledger", "l"):
            rows = self.ledger()[-10:]
            if not rows: return "no closed calls yet"
            return M.ledger_table(list(reversed(rows)))
        if cmd == "cancel" or (cmd == "close" and (tags or pid) and one is None and self.pending_by_tag(tags[0] if tags else "#" + pid.rsplit(":", 1)[-1])):
            # "cancel" / "cancel #40" / "cancel all": drop a call that is still waiting for its price; "close #40" on one does the same
            pend = st.get("pending", {})
            if not pend: return "nothing is waiting"
            key = tags[0] if tags else ("#" + pid.rsplit(":", 1)[-1] if pid else None)
            rs = list(pend.values()) if (args and args[0] == "all") else ([self.pending_by_tag(key)] if key else [list(pend.values())[-1]])
            if not rs or rs[0] is None: return f"no waiting call {key} · waiting: {', '.join(M.tag(r) for r in pend.values())}"
            for r in rs:
                self._cancel_pending(r["id"], "cancelled by hand")
            self.save(); return "cancelled " + ", ".join(M.tag(r) for r in rs)
        if cmd == "close":
            if not ps: return "nothing open" + (" · " + ", ".join(M.tag(r) + " is waiting (cancel to drop it)" for r in st.get("pending", {}).values()) if st.get("pending") else "")
            sym = args[0].upper() if args else (self._latest() or {}).get("symbol")
            targets = [one] if one else (list(ps.values()) if sym == "ALL" else (self.open_for(sym) if args else [self._latest()]))   # a reply or #tag = that call · "close" = latest · "close XAUUSD" = all gold · "close all"
            if not targets: return f"nothing open on {sym} · open: {', '.join(self.symbols())}"
            out = []
            for o in targets:
                price = self._px(prices, o["symbol"])
                out.append(f"{o['symbol']} {o['side']} @ {o['fill']:g} {M.tag(o)}: closed at {price:g}" if self.close(o["id"], price, "closed by hand") else f"{o['symbol']}: no price")
            self.save(); return "\n".join(out)
        if cmd == "pause":
            st["paused"] = True; self.save(); return "paused: no new calls will be taken" + (" (open calls keep running)" if ps else "")
        if cmd == "resume":
            st["paused"] = False; self.save(); return "resumed: taking calls again"
        if cmd == "size" and args:
            sym, val = (DEFAULT, args[0]) if len(args) == 1 else (args[0].upper(), args[1])
            if sym not in INSTRUMENTS: return f"unknown instrument {sym} · known: {', '.join(INSTRUMENTS)}"
            try:
                st["sizes"][sym] = float(val); st["oz"] = self.size(DEFAULT); self.save()
                return f"size set to {self.size(sym):g} {info(sym)['unit']} per {sym} call (from the next call)"
            except ValueError:
                return "usage: size 2 · size BTCUSD 0.5"
        if cmd == "mirror" and args and self.broker:
            self.broker.place = args[0] == "on"; st["mirror"] = self.broker.place; self.save()
            placed = []
            if self.broker.place:
                for p in ps.values():                  # open paper calls not yet on IG: place them now
                    s = p["symbol"]
                    if not p.get("deal_id"):
                        p["deal_id"] = self.broker.open(s, p["side"], p["units"], p["sl"], p["tps"][0] if p["tps"] else None); self.save()
                        if p["deal_id"] and self._ig_tp(p) != (p["tps"][0] if p["tps"] else None):
                            self.broker.move_stop(s, p["deal_id"], p["sl"], self._ig_tp(p))
                        placed.append(f"{s}: deal {p['deal_id']}" if p["deal_id"] else f"{s}: IG refused · {self.broker.last_error}")
            return f"🪞 mirror {'on: calls will also be placed on the IG demo (stays on across restarts)' if self.broker.place else 'off'}" + ("\n" + "\n".join(placed) if placed else "")
        if cmd == "mirror":
            return "no IG connection" if not self.broker else "usage: mirror on | mirror off"
        if cmd == "last":
            rows = [json.loads(l) for l in self.msgs_path.read_text().splitlines() if l.strip()][-5:] if self.msgs_path.exists() else []
            if not rows: return "no messages seen yet"
            return "\n".join(f"{(r['ts'] or '')[11:16]} [{r['kind']}{' ' + r['side'] if r.get('side') else ''}{' ' + r['symbol'] if r.get('symbol') else ''}] {r['text'][:70]}" for r in reversed(rows))
        if cmd == "test":
            # "test" -> a fake gold call at the live price with stop/target $1 away so it closes within seconds; "test <channel text>" -> that
            # exact text as if the channel posted it. Test trades are tagged, DM'd with 🧪, and never counted in the ledger.
            text = " ".join(args) if args else None
            if not text:
                if gold is None: return "no price yet"
                d = max(1.0, (self.broker.min_stop(DEFAULT) if self.broker else 1.0) + 0.5)
                text = f"XAUUSD BUY NOW {gold:.0f}\nSl {gold - d:.1f}\nTp {gold + d:.1f}"
            sig = parse(text, None, datetime.now(timezone.utc).isoformat())
            if sig.kind != "entry": return f"parser read that as '{sig.kind}', not a call"
            self.state["testing"] = True
            self.on_signal(sig, prices)
            return f"🧪 test call taken: {sig.side} {sig.symbol or DEFAULT} at {sig.entry}, stop {sig.sl}, tp {sig.tps} · closes on the first touch; watch for the DMs"
        if cmd == "call":
            # "call <channel text>" -> take that text as a real call, now, at the live price (for a call the parser missed or a corrected one)
            text = " ".join(args)
            if not text: return "usage: call XAUUSD SELL NOW 4017 SL 4021 · or any text the channel would post"
            sig = parse(text, None, datetime.now(timezone.utc).isoformat())
            if sig.kind != "entry" and re.search(r"\b(buy|sell)\b", text, re.I) and not re.search(r"\d", text):
                sig = parse(text + " now", None, datetime.now(timezone.utc).isoformat())      # "call XAUUSD BUY": in at the market
            if sig.kind != "entry": return f"parser read that as '{sig.kind}', not a call"
            before = set(self.state["positions"])
            self.on_signal(sig, prices)
            opened = [p["symbol"] for k, p in self.state["positions"].items() if k not in before]
            return f"📞 call taken: {', '.join(opened)}" if opened else "the call was not taken (see the message above)"
        if cmd in ("copy", "last-call", "lastcall"):
            # the last call the channel posted, ready to copy, fix by hand and send back as "call ..."
            rows = [json.loads(l) for l in self.msgs_path.read_text().splitlines() if l.strip()] if self.msgs_path.exists() else []
            calls = [r for r in rows if r.get("kind") == "entry"]
            if not calls: return "no call seen yet"
            r = calls[-1]
            return f"last call ({(r['ts'] or '')[5:16].replace('T', ' ')} UTC) · copy, fix, send:\ncall {r['text']}"
        if cmd in ("sl", "tp") and args:
            # "sl 3993" / "tp XAUUSD 4020": fix the stop or the target of an open call by hand
            sym, val = ((self._latest() or {}).get("symbol"), args[0]) if len(args) == 1 else (args[0].upper(), args[1])
            o = one or (self.pos(sym) if sym else None)
            sym = o["symbol"] if o else sym
            if not o: return "nothing open" + (f" on {sym} · open: {', '.join(self.symbols())}" if ps else "")
            try:
                level = self.expand(float(val.replace(",", ".")), self._px(prices, sym) or o["fill"])
            except ValueError:
                return "usage: sl 3993 · tp 4020 · sl BTCUSD 80200"
            if cmd == "sl":
                if (level < o["posted"]) != (o["side"] == "BUY") and level != o["posted"]:
                    return f"a {o['side']} at {o['posted']:g} cannot have its stop at {level:g} (profit side) · not changed"
                o["moves"].append({"ts": datetime.now(timezone.utc).isoformat(), "sl": level, "from": o["sl"], "hand": True}); old_v, o["sl"] = o["sl"], level
                self._ig_move(o, level, self._ig_tp(o))
                self.note(f"{sym} stop set by hand {old_v} -> {level:g}"); self.save()
                return f"🛑 stop {old_v} → {level:g} on the open {o['side']} {sym}"
            if (level > o["posted"]) != (o["side"] == "BUY"):
                return f"a {o['side']} at {o['posted']:g} cannot have its target at {level:g} (loss side) · not changed"
            old_t, o["tps"] = list(o["tps"]), [level] + [t for t in o["tps"] if t != level]
            self._ig_move(o, o["sl"], self._ig_tp(o))
            self.note(f"{sym} target set by hand {old_t} -> {o['tps']}"); self.save()
            return f"🏁 target {old_t or '—'} → {level:g} on the open {o['side']} {sym}"
        if cmd == "secure":
            # "secure 100 150": stop to entry at +100 pips, keep half the run from +150 · "secure off" · "secure": show
            if not args:
                c = st["secure"]; return f"🔒 secure: stop to entry at +{c['be']} pips, keep half from +{c['lock']}" if c else "🔒 secure off"
            if args[0] in ("off", "0"):
                st["secure"] = None; self.save(); return "🔒 secure off: only the channel moves stops now"
            try:
                be = int(args[0]); lock = int(args[1]) if len(args) > 1 else max(be, int(be * 1.5))
            except ValueError:
                return "usage: secure 100 150 · secure off"
            st["secure"] = {"be": be, "lock": lock}; self.save()
            return f"🔒 secure on: stop to entry at +{be} pips, keep half the run from +{lock} (steps of 50) · survives restarts"
        if cmd == "split":
            # "split 50": close half at the first target and run the rest to the second · "split off": close all at the first
            if not args:
                return f"🏁½ split: {self.split_pct()}% out at the first target, the rest runs to the second" if self.split_pct() else "🏁½ split off: all out at the first target"
            if args[0] in ("off", "0"):
                st["split"] = 0; self.save(); return "🏁½ split off: the whole call closes at the first target"
            try:
                pct = int(args[0]); assert 1 <= pct <= 99
            except (ValueError, AssertionError):
                return "usage: split 50 · split off"
            st["split"] = pct; self.save()
            return f"🏁½ split on: {pct}% out at the first target, stop to entry, the rest runs to the second · survives restarts"
        if cmd in ("be", "breakeven", "secure") and not args:
            o = one or self._latest()                    # stop to the entry of that call, by hand
            if not o: return "nothing open"
            if self._secure_to(o, o["fill"], "by hand, stop to entry", prices):
                self.save(); return f"🔒 stop to entry {o['fill']:g} on {o['side']} {o['symbol']} {M.tag(o)}"
            return f"stop is already at {o['sl']:g} or tighter on {o['side']} {o['symbol']} {M.tag(o)} · not changed"
        if cmd in ("signal", "sig"):
            return "asking Claude takes up to a minute and runs in the live bot · send signal there"
        if cmd == "reviews":
            return reviewer.summary(self.dir)
        if cmd == "review" and args and args[0] in ("on", "off"):
            st["review"] = args[0] == "on"; self.save()
            if st["review"] and not reviewer.api_key(self.dir):
                return "🤖 review on, but no key: put it in ANTHROPIC_API_KEY or data/telegram/anthropic.key"
            return f"🤖 review {'on: every call gets a second opinion from Claude' if st['review'] else 'off'}"
        if cmd == "double":
            # "double on": a call with two targets trades twice the usual size, so half out leaves a normal position · "double off"
            if not args:
                return f"✌️ double {'on' if st.get('double', True) else 'off'}: a two-target call trades {'twice' if st.get('double', True) else 'the usual'} size" + ("" if self.split_pct() else " · split is off, so nothing is doubled")
            if args[0] not in ("on", "off"):
                return "usage: double on · double off"
            st["double"] = args[0] == "on"; self.save()
            return (f"✌️ double on: a call with two targets opens at {2 * self.size(DEFAULT):g} {info(DEFAULT)['unit']} instead of {self.size(DEFAULT):g}; half closes at the first target, the other half runs · the stop risks twice as much until then"
                    if st["double"] else f"✌️ double off: every call trades {self.size(DEFAULT):g} {info(DEFAULT)['unit']}; with two targets half of that closes at the first")
        if cmd == "wait":
            # "wait off" (default): a call past its level is taken at once while there is more to win than to lose · "wait on": always wait
            if args and args[0] not in ("on", "off"):
                return "usage: wait on · wait off"
            if args:
                st["wait"] = args[0] == "on"; self.save()
            return ("⏳ wait on: a call posted away from the price always waits for the price to come to its level" if st.get("wait")
                    else "⚡ wait off: a call posted away from the price is taken at once while the target is still further than the stop; otherwise it waits for its level · calls that say pending always wait")
        if cmd == "watch":
            if not args or args[0] in ("off", "stop", "0"):
                st["watch_sec"] = 0; self.save(); return "👁 watch off"
            m = re.fullmatch(r"(\d+)\s*(s|sec|m|min|h)?", args[0])
            if not m: return "usage: watch 30s · watch 1m · watch 5m · watch off"
            n, unit = int(m.group(1)), (m.group(2) or "s")[0]
            st["watch_sec"] = max(10, n * {"s": 1, "m": 60, "h": 3600}[unit]); self.save()
            return f"👁 watch on: an update every {st['watch_sec']}s while a call is open (survives restarts) · 'watch off' to stop"
        if cmd in ("help", "?"):
            return M.help_text()
        return f"unknown command '{cmd}' · try help"

    def reconcile(self, days: int = 30):
        """IG's closed deals against the ledger, trade by trade: where the mirror and the paper book disagree, and by how much."""
        deals = self.broker.deals_since(days)
        if isinstance(deals, dict):
            return f"⚠️ IG: {deals['error']}"
        led = [r for r in self.ledger() if r.get("opened") and not r.get("test")]
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        led = [r for r in led if r["opened"] >= since]
        used = set(); pairs = []; ig_only = []
        for d in deals:
            try:
                t = datetime.fromisoformat(d["open"]).replace(tzinfo=timezone.utc)
            except ValueError:
                ig_only.append(d); continue
            near = [(i, r) for i, r in enumerate(led) if i not in used and abs((datetime.fromisoformat(r["opened"]) - t).total_seconds()) < 7200]   # a call booked from the channel message time may reach IG an hour later after a restart
            if not near:
                ig_only.append(d); continue
            i, r = min(near, key=lambda ir: abs((datetime.fromisoformat(ir[1]["opened"]) - t).total_seconds()))
            group = [(j, m) for j, m in enumerate(led) if r.get("id") and m.get("id") == r["id"]] or [(i, r)]
            for j, _ in group:
                used.add(j)
            pairs.append((d, [m for _, m in group]))
        # a doubled call is two IG deals against one ledger id: fold the second deal into the first pair
        folded = {}
        for d, rows in pairs:
            key = rows[0].get("id") or rows[0]["opened"]
            if key in folded:
                folded[key][0].append(d)
            else:
                folded[key] = ([d], rows)
        book_only = [r for i, r in enumerate(led) if i not in used]
        ig_total = sum(d["pnl"] for d in deals); book_total = sum(r["pnl"] for r in led if not r.get("not_counted"))
        return M.reconcile(days, ig_total, book_total, list(folded.values()), ig_only, book_only, self._ig_line())

    def save(self):
        self._sync_open()
        tmp = self.state_path.with_suffix(".tmp"); tmp.write_text(json.dumps(self.state, indent=1)); os.replace(tmp, self.state_path)

    def note(self, text):
        self.state["log"] = (self.state["log"] + [f"{datetime.now(DUBAI):%m/%d %H:%M}  {text}"])[-40:]
        log(text)

    def record_msg(self, sig):
        with self.msgs_path.open("a") as f:
            f.write(json.dumps({"ts": sig.ts, "msg_id": sig.msg_id, "kind": sig.kind, "side": sig.side, "symbol": sig.symbol, "entry": sig.entry, "sl": sig.sl, "tps": sig.tps, "to_entry": sig.to_entry, "text": sig.text[:300]}) + "\n")

    def is_new_version(self, sig) -> bool:
        """An edited follow-up is worth running again only when what it asks for changed (the channel edits "130pip" to
        "170pip" and adds emojis; those edits must not re-apply a stop move)."""
        prev = self.last_record(sig.msg_id)
        if not prev:
            return True
        return (prev.get("kind"), prev.get("sl"), prev.get("tps") or [], bool(prev.get("to_entry"))) != (sig.kind, sig.sl, sig.tps or [], bool(sig.to_entry))

    def last_record(self, msg_id: int) -> dict | None:
        """What we recorded for a channel message (its latest record), or None."""
        try:
            rows = [json.loads(l) for l in self.msgs_path.read_text().splitlines() if l.strip()]
            return next((r for r in reversed(rows) if r.get("msg_id") == msg_id), None)
        except Exception:
            return None

    def last_msg_id(self) -> int:
        """The newest channel message we have recorded (for catching up after a restart)."""
        try:
            ids = [json.loads(l).get("msg_id") or 0 for l in self.msgs_path.read_text().splitlines() if l.strip()]
            return max(ids) if ids else 0
        except Exception:
            return 0

    # --- trading ---
    def on_signal(self, sig, prices):
        if not getattr(sig, "activated", False):
            self.record_msg(sig)
        ps = self.state["positions"]
        if sig.kind == "cancel":
            r = self.pending_for(sig.symbol)
            if r:
                self._cancel_pending(r["id"], "the channel cancelled it")
            self.save(); return
        if sig.kind == "entry":
            symbol = sig.symbol or DEFAULT
            if symbol.startswith("?"):
                self.note(f"entry skipped: unknown instrument {symbol[1:]} · {sig.text[:80]}"); self.save()
                self.notify(M.ignored(f"{sig.side} call on {symbol[1:]}", f"{symbol[1:]} is not in instruments.py", sig.text)); return
            if self.state.get("paused"):
                self.note(f"paused · skipped {sig.side} {symbol} call at {sig.entry}"); self.save(); return
            price = self._px(prices, symbol)
            market = sig.entry is None                    # "buy gold now": the level is the market
            if market:
                if price is None:
                    self.note(f"entry skipped: no price for {symbol}"); self.save(); return
                sig.entry = price
            if price is not None:                         # shorthand levels (17 for 4017) are completed next to the live price
                sig.entry, sig.sl, sig.tps = self.expand(sig.entry, price), self.expand(sig.sl, price), [self.expand(t, price) for t in sig.tps]
                if sig.far is not None and sig.side and not sig.now:   # "بيع من 3575-3583": the near edge is the level, the far one is where the channel adds
                    far = self.expand(sig.far, price)
                    near = min(sig.entry, far) if sig.side == "SELL" else max(sig.entry, far)
                    sig.far = max(sig.entry, far) if sig.side == "SELL" else min(sig.entry, far); sig.entry = near
            if price is not None and sig.side and sig.sl and (sig.sl < sig.entry) != (sig.side == "BUY"):
                # "BUY 4000 Sl 4093": the stop is on the profit side. The members read it as 3993; so do we when the last two
                # digits complete to a level on the loss side within range. Otherwise the call is refused below.
                cand = self.expand(sig.sl % 100, price)
                if cand is not None and cand != sig.sl and (cand < sig.entry) == (sig.side == "BUY") and abs(cand - price) <= price * self._band(symbol) / 100:
                    self.note(f"stop {sig.sl:g} read as {cand:g}: a {sig.side} cannot have its stop on the profit side")
                    self.notify(M.stop_corrected(sig.side, symbol, sig.entry, sig.sl, cand))
                    sig.sl = cand
            if not sig.side:                              # "enter now 17 stop 21": the stop above the entry makes it a SELL; "AT 4035 TP 4044": the target above makes it a BUY
                if sig.sl and sig.sl != sig.entry:
                    sig.side = "SELL" if sig.sl > sig.entry else "BUY"
                elif sig.tps and sig.tps[0] != sig.entry:
                    sig.side = "BUY" if sig.tps[0] > sig.entry else "SELL"
                else:
                    self.note(f"entry skipped: no side and no stop or target to tell it from · {sig.text[:80]}"); self.save()
                    self.notify(M.ignored(f"call on {symbol}", "it says neither BUY nor SELL and has no stop or target", sig.text)); return
            bad = self.sanity(sig, price, symbol)
            if bad:                                       # a BTC call parsed as gold once opened a BUY at 3996 with a stop at 80240: "stop hit", +762k
                self.note(f"entry skipped: {bad} · {sig.text[:80]}"); self.save()
                self.notify(M.ignored(f"{sig.side} {symbol} call", bad, sig.text)); return
            if price is None:
                self.note(f"entry skipped: no price for {symbol}"); self.save()
                self.notify(M.ignored(f"{sig.side} {symbol} call", f"no price feed for {symbol}", sig.text)); return
            band = price * self._band(symbol) / 100
            good = [t for t in sig.tps if (t > sig.entry) == (sig.side == "BUY") and abs(t - price) <= band]   # a target must be on the profit side and in range
            if len(good) != len(sig.tps):
                self.note(f"ignored target(s) on the wrong side or out of range: {[t for t in sig.tps if t not in good]}")
            for r in list(self.state.get("pending", {}).values()):        # an opposite call cancels what waits on this market
                if r["symbol"] == symbol and r["side"] != sig.side:
                    self._cancel_pending(r["id"], f"the channel posted a {sig.side} instead")
            running = self.open_for(symbol)
            o = running[-1] if running else None
            if o:
                age = (datetime.now(timezone.utc) - datetime.fromisoformat(o["opened"])).total_seconds() if o.get("opened") else 1e9
                if o["side"] == sig.side and abs(sig.entry - o["posted"]) <= price * 0.001 and age <= 20 * 60:
                    # "نبيع الان من 4053" then, five minutes later, "SELL NOW 4053 Sl 4060 Tp 4043": the same call, now with its details
                    changed = []
                    if sig.msg_id is not None and sig.msg_id not in o.setdefault("msg_ids", []):
                        o["msg_ids"].append(sig.msg_id)   # this message is the same call: its edits belong to it, and it is never taken again
                    self.mark_taken(sig.msg_id)
                    if o.get("market") and not market:    # the call went in at the market; now the channel names its level
                        o["posted"] = sig.entry; o.pop("market", None); changed.append(f"level {sig.entry:g}")
                    if sig.sl and sig.sl != o["sl"]:
                        o["moves"].append({"ts": sig.ts, "sl": sig.sl, "from": o["sl"]}); changed.append(f"stop {o['sl']} → {sig.sl:g}"); o["sl"] = sig.sl
                    if good and good != o["tps"]:
                        changed.append(f"targets {o['tps'] or '—'} → {good}"); o["tps"] = good
                    grew = self._top_up(o, price)           # two targets now: double the size so it can be halved
                    if grew:
                        changed.append(grew)
                    if changed:
                        self._ig_move(o, o["sl"], self._ig_tp(o))
                    self.note(f"{symbol} same call restated" + (": " + ", ".join(changed) if changed else "") + f" · {sig.text[:60]}")
                    self.notify(M.restated(o, changed, sig.text), o["id"])
                    self.save(); return
            if self._waits(sig, price, symbol):           # the level is away from the price on the better side: wait for it
                self._add_pending(sig, symbol, price, good); return
            for o in running:
                # the channel adds a second entry while the first runs ("those who did not exit continue"): a same-side call is
                # opened beside the running ones, which keep their own stop and targets (the channel and the house rules manage
                # each call). An opposite-side call replaces them. Past MAX_PER_SYMBOL the oldest makes room.
                if o["side"] == sig.side and len(self.open_for(symbol)) < self.MAX_PER_SYMBOL:
                    continue
                self.close(o["id"], price, "new call posted", sig.ts)
            doubled = self.doubles(len(good)) and not self.state.get("testing")
            units = self.size(symbol) * (2 if doubled else 1)
            p = {"symbol": symbol, "side": sig.side, "posted": sig.entry, "fill": price, "sl": sig.sl, "sl_posted": sig.sl, "tps": good,
                 "opened": sig.ts or datetime.now(timezone.utc).isoformat(), "msg_id": sig.msg_id, "high": price, "low": price, "moves": [],
                 "units": units, "oz": units, "pip": info(symbol)["pip"], "text": sig.text[:200], "msg_ids": [sig.msg_id] if sig.msg_id is not None else [],
                 "source": getattr(sig, "source", None) or "channel"}
            self.mark_taken(sig.msg_id)
            if doubled:
                p["doubled"] = True
            if market:
                p["market"] = True
            if self.state.pop("testing", False):
                p["test"] = True
            is_test = bool(p.get("test"))
            if not is_test:
                self.state["calls"] += 1
            if getattr(sig, "pid", None):                  # a pending call that just filled keeps the tag it was announced with
                p["id"] = sig.pid
            else:
                self.state["seq"] += 1; p["id"] = f"{symbol}:{self.state['seq']}"
            if sig.far is not None:
                p["far"] = sig.far
            ps[p["id"]] = p
            if self.broker:
                p["deal_id"] = self.broker.open(symbol, sig.side, units, sig.sl, good[0] if good else None)
                if p["deal_id"] and self._ig_tp(p) != (good[0] if good else None):     # two targets and IG can split: IG holds the second
                    self.broker.move_stop(symbol, p["deal_id"], sig.sl, self._ig_tp(p))
                if self.broker.place and not p["deal_id"] and not is_test:
                    # IG refused the order: the trade never existed, so it is followed but never scored (11/24: a -31.80 that IG never took)
                    p["not_counted"] = f"IG did not take it: {self.broker.last_error}"
                    self.state["calls"] -= 1
            self.note(f"{sig.side} {symbol} · {'at market' if market else f'posted {sig.entry}'} · filled {price:g} · sl {sig.sl} · tp {good}")
            mirror = None
            if self.broker and self.broker.place:
                c = self.broker.contracts(symbol, units); m = self.broker.market(symbol) or {"contract": 1.0}
                mirror = M.mirror_failed(self.broker.last_error, not_counted=bool(p.get("not_counted"))) if self.broker.last_error else M.mirror_ok(c, c * m["contract"], info(symbol)["unit"], p.get("deal_id"))
            self.notify(M.entry(p, sig.text, market, is_test, mirror, past=getattr(sig, "past", None)), p["id"])
        elif sig.kind == "move_sl" and (sig.sl or sig.to_entry or sig.tps):
            o = self._target(sig)
            r = None if o else self.pending_for(sig.symbol)
            if r and (sig.sl or sig.tps):                 # "ستوب 3570" / "هدف 3547" for a call still waiting: on the pending call
                ref = self._px(prices, r["symbol"]) or r["posted"]; changed = []
                if sig.sl:
                    lv = self.expand(sig.sl, ref)
                    if (lv > r["posted"]) == (r["side"] == "SELL"): changed.append(f"stop {r.get('sl') or '—'} → {lv:g}"); r["sl"] = lv
                if sig.tps:
                    tps = [self.expand(t, ref) for t in sig.tps]; good = [t for t in tps if (t < r["posted"]) == (r["side"] == "SELL")]
                    if good: changed.append(f"targets {r.get('tps') or '—'} → {good}"); r["tps"] = good
                if changed:
                    self.note(f"{r['symbol']} pending {M.tag(r)}: " + ", ".join(changed)); self.notify(M.pending(r, ref, changed), r["id"])
            if o:
                ref = self._px(prices, o["symbol"]) or o["fill"]
                if sig.to_entry and sig.after_pips and self._best_pips(o) < sig.after_pips:
                    # "بعد تحقيق 50 نقطه امن دخولك": not yet 50 pips ahead; the tick moves the stop when it gets there (11/25: moved at +23)
                    o["secure_at"] = sig.after_pips
                    self.note(f"{o['symbol']} channel: stop to entry once +{sig.after_pips} pips (best so far +{self._best_pips(o):.0f}) · waiting")
                    self.notify(M.secure_later(o, sig.after_pips, self._best_pips(o), sig.text), o["id"])
                elif sig.sl or sig.to_entry:
                    level = o["fill"] if sig.to_entry else self.expand(sig.sl, ref)      # "secure your entry": our own entry, not the posted level
                    self._channel_stop(o, level, protective=sig.secure or sig.to_entry, said=sig.text)
                if sig.tps:
                    self._channel_target(o, [self.expand(t, ref) for t in sig.tps], self._px(prices, o["symbol"]))
        elif sig.kind == "set_tp" and sig.tps:
            o = self._target(sig)
            r = None if o else self.pending_for(sig.symbol)
            if r:
                ref = self._px(prices, r["symbol"]) or r["posted"]
                good = [t for t in [self.expand(t, ref) for t in sig.tps] if (t < r["posted"]) == (r["side"] == "SELL")]
                if good and good != r.get("tps"):
                    r["tps"] = good; self.note(f"{r['symbol']} pending {M.tag(r)}: targets {good}"); self.notify(M.pending(r, ref, [f"targets → {good}"]), r["id"])
            if o:
                px_ = self._px(prices, o["symbol"])
                self._channel_target(o, [self.expand(t, px_ or o["fill"]) for t in sig.tps], px_)
        elif sig.kind == "close":
            o = self._target(sig)
            if o and sig.which is not None and not sig.cond:
                # "اغلق 80": the channel closes its entry at 3680. Ours if we hold one there; otherwise ours stays (11/30: "close 80"
                # closed our 3690 sell at breakeven, and the 3690 ran 400 pips)
                px = self._px(prices, o["symbol"]); w = self.expand(sig.which, px or o["fill"]); tol = 10 * info(o["symbol"])["pip"]
                held = [p for p in self.open_for(o["symbol"]) if abs(p["posted"] - w) <= tol or abs(p["fill"] - w) <= tol]
                if not held:
                    self.note(f"{o['symbol']} channel closes its entry at {w:g}; ours is at {o['posted']:g} · kept")
                    self.notify(M.close_kept(o, w, sig.text), o["id"]); self.save(); return
                o = held[-1]
            if o and sig.cond:                            # "if the half-hour closes above 3530.5 we exit": checked when that candle closes
                self._set_condition(o, sig, self._px(prices, o["symbol"]))
            elif o and sig.level is not None:             # "عند 3740 اغلق نصف العقد": out (half) when the price gets there, not now
                px = self._px(prices, o["symbol"]); lv = self.expand(sig.level, px or o["fill"])
                if (lv < o["posted"]) == (o["side"] == "SELL"):
                    old = list(o["tps"]); o["tps"] = [lv] + [t for t in o["tps"] if t != lv]
                    if sig.half: o["half_next"] = True
                    if self.broker: self._ig_move(o, o["sl"], self._ig_tp(o))
                    self.note(f"{o['symbol']} channel: {'half ' if sig.half else ''}out at {lv:g} · targets {old} -> {o['tps']}")
                    self.notify(M.target_set(o, lv, old[0] if old else None, "channel: " + ("half out there" if sig.half else "out there")), o["id"])
                else:
                    self.note(f"{o['symbol']} close level {lv:g} is on the wrong side of a {o['side']} at {o['posted']:g} · ignored")
            elif o and sig.half and sig.tp_n is None:     # "اغلق نصف العقد": half out now, the rest runs
                px = self._px(prices, o["symbol"])
                if px is not None and not (self.split_pct() and not o.get("half_done") and self.half_out(o, px, "channel said close half", sig.ts)):
                    self.close(o["id"], px, "channel said close / TP done", sig.ts)
            elif o:
                px = self._px(prices, o["symbol"])
                if sig.tp_n in (0, 1) and len(o["tps"]) > 1 and self.split_pct() and not o.get("half_done") and px is not None:
                    self.half_out(o, px, "channel said TP1 done", sig.ts)        # "TP1 DONE", or a bare "TP DONE" while a further target is left: half out, the rest runs
                else:
                    self.close(o["id"], px, "channel said close / TP done", sig.ts)
        elif sig.kind == "noise" and sig.cond and self.state["positions"]:
            self.notify(M.condition_noted(sig.text))        # "اذا ضربت تامين انتظر": the owner reads it; nothing to do
        self.save()

    def _set_condition(self, o: dict, sig, price):
        """A conditional exit from the channel: at the close of the next cond_tf-minute candle, out if the price is beyond the level."""
        tf = sig.cond_tf or 5
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        mins = (now.hour * 60 + now.minute) // tf * tf + tf
        at = now.replace(hour=0, minute=0) + timedelta(minutes=mins)
        o["cond"] = {"dir": sig.cond_dir, "level": sig.cond_level, "at": at.isoformat(), "tf": tf, "text": sig.text[:160]}
        self.note(f"{o['symbol']} condition: out if the {tf}-min candle closes {sig.cond_dir} {sig.cond_level:g} · checked {at:%H:%M} UTC")
        self.notify(M.condition_set(o, o["cond"], price), o["id"])

    def _check_condition(self, o: dict, price: float) -> bool:
        c = o.get("cond")
        if not c or datetime.now(timezone.utc) < datetime.fromisoformat(c["at"]):
            return False
        met = price > c["level"] if c["dir"] == "above" else price < c["level"]
        o.pop("cond", None)
        if met:
            self.close(o["id"], price, f"channel's condition met: closed {c['dir']} {c['level']:g}")
            return True
        self.note(f"{o['symbol']} condition not met ({price:g} not {c['dir']} {c['level']:g}) · staying in")
        self.notify(M.condition_result(o, c, price), o["id"])
        return False

    def watch_messages(self, prices) -> list[tuple]:
        """One (message, call id) per open call, oldest first. The last one carries the account line."""
        ps = sorted(self.state["positions"].values(), key=lambda p: p.get("opened") or "")
        out = []
        for n, o in enumerate(ps, 1):
            sym = o["symbol"]; price = self._px(prices, sym)
            footer = (self._ig_line().strip() or None) if n == len(ps) else None
            if price is None:
                out.append((self._out(M.watcher(M.position_block(o, None), n, len(ps), footer)), o["id"])); continue
            buy = o["side"] == "BUY"; move = (price - o["fill"]) if buy else (o["fill"] - price)
            mins = int((datetime.now(timezone.utc) - datetime.fromisoformat(o["opened"])).total_seconds() // 60) if o.get("opened") else 0
            on_ig = bool(self.broker and o.get("deal_id"))
            money = usd(sym, move * self.broker.contracts(sym, o["units"]) * (self.broker.market(sym) or {"contract": 1.0})["contract"], price) if on_ig else usd(sym, move * o["units"], price)
            out.append((self._out(M.watcher(M.position_block(o, price, mins, money, on_ig), n, len(ps), footer)), o["id"]))
        return out

    def watch_update(self, prices) -> str | None:
        msgs = self.watch_messages(prices)
        return "\n\n".join(M.plain(m) for m, _ in msgs) if msgs else None

    def _ig_line(self) -> str:
        if not (self.broker and self.broker.place):
            return ""
        b = self.broker.balance()
        if not b or b.get("error") or b.get("equity") is None:
            return ""
        pl = float(b.get("pnl") or 0); cash = float(b["equity"])
        known = {d for o in self.state["positions"].values() for d in self._deals(o)}
        stray = [p for p in (b.get("positions") or []) if len(p) >= 5 and p[4] not in known]
        warn = f"\n⚠️ IG holds {len(stray)} position(s) the book does not know about: {', '.join(f'{p[0]} {p[1]} @ {p[2]}' for p in stray)} · close it on the IG platform if it should not be there" if stray else ""
        return f"IG equity ${cash + pl:,.2f} · cash ${cash:,.2f}" + warn

    def on_tick(self, prices):
        """Mark every open call to its own price; close on a stop or first-target touch. Also caches prices for the dashboard."""
        ps = self.state["positions"]
        seen = {}
        for pid in list(self.state.get("pending", {})):
            r = self.state["pending"].get(pid)
            if not r:
                continue
            sym = r["symbol"]; price = seen.get(sym) if sym in seen else self._px(prices, sym)
            if price is None:
                continue
            seen[sym] = price; sell = r["side"] == "SELL"
            age_h = (datetime.now(timezone.utc) - datetime.fromisoformat(r["created"])).total_seconds() / 3600 if r.get("created") else 0
            if r.get("sl") and ((sell and price >= r["sl"]) or (not sell and price <= r["sl"])):
                self._cancel_pending(pid, f"the price reached the stop level {r['sl']:g} before the entry")
            elif r.get("tps") and ((sell and price <= r["tps"][0]) or (not sell and price >= r["tps"][0])):
                self._cancel_pending(pid, f"the price reached the target {r['tps'][0]:g} before the entry")
            elif age_h > PENDING_HOURS:
                self._cancel_pending(pid, f"the price never came to {r['posted']:g} in {PENDING_HOURS} hours")
            elif (sell and price >= r["posted"]) or (not sell and price <= r["posted"]):
                self._activate(r, price)
        for pid in list(ps):
            o = ps[pid]; sym = o["symbol"]; price = seen.get(sym) if sym in seen else self._px(prices, sym)
            if price is None:
                continue
            seen[sym] = price
            o["high"], o["low"] = max(o["high"], price), min(o["low"], price)
            buy = o["side"] == "BUY"
            if o["sl"] and ((buy and price <= o["sl"]) or (not buy and price >= o["sl"])):
                self.close(pid, o["sl"], "stop hit"); continue
            tp = o["tps"][0] if o["tps"] else None
            if tp and ((buy and price >= tp) or (not buy and price <= tp)):
                if (len(o["tps"]) > 1 or o.get("half_next")) and self.split_pct() and not o.get("half_done"):
                    o.pop("half_next", None); self.half_out(o, tp, "target 1 hit"); continue
                self.close(pid, tp, "target 2 hit" if o.get("half_done") else "target 1 hit"); continue
            if o.get("cond") and self._check_condition(o, price):
                continue
            self._house_rules(o, prices)
        gold = seen.get(DEFAULT) if DEFAULT in seen else self._px(prices, DEFAULT)
        if gold is not None:
            self.state["price"] = gold; seen[DEFAULT] = gold
        self.state["prices"] = seen
        self._sync_open()

    def _channel_stop(self, o: dict, level: float, protective: bool = False, said: str | None = None):
        """The channel says where the stop goes. A move to where it already is does nothing. A protective move ("secure",
        "تامين") only ever tightens. An explicit "move your stop to X" may widen it, but never past the house rule's floor."""
        buy = o["side"] == "BUY"; who = f"the open {'⬆️ BUY' if buy else '⬇️ SELL'} {label(o['symbol'])}"
        if o["sl"] is not None and level == o["sl"]:
            self.note(f"{o['symbol']} channel stop {level:g}: already there"); return
        price = self.state.get("prices", {}).get(o["symbol"])
        if price is not None and ((buy and level > price) or (not buy and level < price)):
            # 11/17: "هدف ثامن 3857" was read as a stop; the book closed "stop hit" while IG, which refuses such a stop, stayed in for 8 days
            self.note(f"{o['symbol']} channel stop {level:g} is past the price {price:g} on the profit side: not a stop · ignored")
            self.notify(M.stop_kept(o, level, o["sl"], "that level is past the price on the profit side, so it is not a stop; kept"), o["id"]); return
        looser = o["sl"] is not None and ((buy and level < o["sl"]) or (not buy and level > o["sl"]))
        floor = o.get("floor")
        if looser and protective:
            self.note(f"{o['symbol']} channel secures at {level:g}, ours is tighter at {o['sl']:g} · kept ours")
            self.notify(M.stop_kept(o, level, o["sl"], "a secure only tightens, ours is already tighter at"), o["id"]); return
        if looser and floor is not None and ((buy and level < floor) or (not buy and level > floor)):
            self.note(f"{o['symbol']} channel stop {level:g} is below the house-rule floor {floor:g} · kept {o['sl']:g}")
            self.notify(M.stop_kept(o, level, floor, "the house rule already locked"), o["id"]); return
        o["moves"].append({"ts": datetime.now(timezone.utc).isoformat(), "sl": level, "from": o["sl"]}); old, o["sl"] = o["sl"], level
        if self.broker:
            self._ig_move(o, level, self._ig_tp(o))
        self.note(f"{o['symbol']} stop moved {old} -> {level:g} (channel)")
        self.notify(M.stop_moved(o, old, level, "channel: " + (said or "")[:120] if said else "channel"), o["id"])

    def _channel_target(self, o: dict, tps: list, price: float | None = None):
        """The channel names a target (or a new one): it goes first, earlier ones stay behind it."""
        buy = o["side"] == "BUY"; who = f"the open {'⬆️ BUY' if buy else '⬇️ SELL'} {label(o['symbol'])}"
        good = [t for t in tps if (t > o["posted"]) == buy]
        if not good:
            self.note(f"{o['symbol']} target(s) {tps} on the wrong side of a {o['side']} at {o['posted']:g} · ignored"); return
        if o["tps"] and o["tps"][0] == good[0]:
            return
        old = list(o["tps"]); o["tps"] = good + [t for t in o["tps"] if t not in good]
        grew = self._top_up(o, price)                   # the targets came a moment after the entry: double now so it can be halved
        if self.broker:
            self._ig_move(o, o["sl"], self._ig_tp(o))
        self.note(f"{o['symbol']} target {old or '—'} -> {o['tps']} (channel)")
        self.notify(M.target_set(o, good[0], old[0] if old else None, grew or ""), o["id"])

    def _secure_to(self, o: dict, level: float, why: str, prices) -> bool:
        """Tighten a call's stop to `level` (never loosen it). Tells the owner."""
        buy = o["side"] == "BUY"
        if o["sl"] is not None and ((buy and level <= o["sl"]) or (not buy and level >= o["sl"])):
            return False
        o["moves"].append({"ts": datetime.now(timezone.utc).isoformat(), "sl": level, "from": o["sl"], "auto": why})
        old, o["sl"] = o["sl"], level
        o["floor"] = level                    # the channel may not widen the stop past this
        if self.broker:
            self._ig_move(o, level, self._ig_tp(o))
        self.note(f"{o['symbol']} stop {old} -> {level:g} · {why}")
        self.notify(M.stop_locked(o, old, level, why), o["id"])
        return True

    def _best_pips(self, o: dict) -> float:
        buy = o["side"] == "BUY"
        return to_pips(o["symbol"], (o["high"] - o["fill"]) if buy else (o["fill"] - o["low"]))

    def _house_rules(self, o: dict, prices):
        """Ladder: after the half-out at the first target, once the best price is halfway to the next target the stop steps up
        to the first target. be: at +be pips the stop goes to the entry. lock: from +lock pips the stop keeps half of the best
        run, in steps of 50 pips."""
        sym = o["symbol"]; buy = o["side"] == "BUY"
        if o.get("half_done") and o.get("tp_hits") and o["tps"]:
            tp1, tp2 = o["tp_hits"][-1], o["tps"][0]
            mid = (tp1 + tp2) / 2
            if (buy and tp2 > tp1 and o["high"] >= mid) or (not buy and tp2 < tp1 and o["low"] <= mid):
                self._secure_to(o, tp1, "ladder: halfway to the next target, stop to the first target", prices)
        best = self._best_pips(o)
        if o.get("secure_at") and best >= o["secure_at"]:            # the channel's own trigger: "after 50 pips, secure your entry"
            n = o.pop("secure_at")
            self._secure_to(o, o["fill"], f"channel: +{n} pips reached, stop to entry", prices)
        c = self.state.get("secure")
        if not c:
            return
        pip = info(sym)["pip"]
        if c.get("lock") and best >= c["lock"]:
            step = int(best // 50) * 50
            keep = step / 2 * pip
            self._secure_to(o, round(o["fill"] + keep if buy else o["fill"] - keep, 5), f"house rule: {step:.0f} pips ahead, keeping {step / 2:.0f}", prices)
        elif c.get("be") and best >= c["be"]:
            self._secure_to(o, o["fill"], f"house rule: {c['be']} pips ahead, stop to entry", prices)

    def half_out(self, o: dict, price: float, how: str, ts=None) -> bool:
        """Close split% of a call at `price`, book it, move the stop on the rest to the entry and let it run to the next target."""
        pct = self.split_pct(); symbol = o["symbol"]; buy = o["side"] == "BUY"
        if not pct or o.get("half_done") or price is None:
            return False
        part = round(o["units"] * pct / 100, 6); rest = round(o["units"] - part, 6)
        ig_note = ""
        if self.broker and o.get("deal_id"):
            if self.can_split_on_ig(o):
                if how != "target 1 hit" or self._ig_tp(o) != price:      # IG's own limit did not do it (it holds the second target)
                    self._ig_close(o, part)
            else:                                                          # IG held the first target for the whole size: IG is out
                o["deal_id"] = None; o["deal_ids"] = []
                ig_note = f"\n🪞 IG closed the whole {o['units']:g} {info(symbol)['unit']} at the first target: half of it is under IG's minimum (double on, or size {2 * o['units']:g}, lets IG split too)"
        move = (price - o["fill"]) if buy else (o["fill"] - price)
        pnl = round(usd(symbol, move * part, price), 2)
        rec = {**o, "units": part, "closed": ts or datetime.now(timezone.utc).isoformat(), "exit": price, "how": f"{how} · {pct}% out", "pnl": pnl,
               "pips": round(to_pips(symbol, move), 1), "pips_posted": round(to_pips(symbol, (price - o["posted"]) if buy else (o["posted"] - price)), 1), "part": True}
        rec.pop("moves", None)
        first = o["tps"][0] if o["tps"] else price                       # the target this half-out answers to: reached, or called done by the channel
        o["units"] = rest; o["oz"] = rest; o["half_done"] = True; o["tp_hits"] = o.get("tp_hits", []) + [first]
        o["tps"] = o["tps"][1:]                                           # the rest aims at the next target
        if o.get("test"):
            with (self.dir / "tests.jsonl").open("a") as f:
                f.write(json.dumps({**rec, "how": "TEST · " + rec["how"]}) + "\n")
        else:
            with self.ledger_path.open("a") as f:
                f.write(json.dumps(rec) + "\n")
            self.recount(quiet=True)
        self.note(f"{symbol} {pct}% out @ {price:g} · {how} · {pnl:+.2f} · {rest:g} {info(symbol)['unit']} run to {o['tps'][0] if o['tps'] else 'the stop'}")
        self.notify(M.half_out(o, pct, price, how, pnl, rec["pips"], part, rest, o["tps"][0] if o["tps"] else None, ig_note.strip()), o["id"])
        self._secure_to(o, o["fill"], "half out, stop to entry", None)
        if self.broker and o.get("deal_id"):
            self._ig_move(o, o["sl"], self._ig_tp(o))
        self._sync_open()
        return True

    def close(self, pid: str, price, how, ts=None) -> bool:
        ps = self.state["positions"]; o = ps.get(pid)
        if not o or price is None:
            return False
        symbol = o["symbol"]
        if self.broker and how not in ("stop hit", "target 1 hit", "target 2 hit"):   # IG's own stop/limit already closed those
            self._ig_close(o, o["units"])
        elif self.broker and self._deals(o):
            # ... unless IG never held that level (a stop IG refused, a move that failed): then IG is still in. On 11/17 a call the
            # book closed as "stop hit" stayed open on IG for eight days.
            still = self.broker.open_deals() if hasattr(self.broker, "open_deals") else None
            if still is not None and any(d in still for d in self._deals(o)):
                self.note(f"{symbol} IG still holds {o.get('deal_id')} after our {how}: closing it there at the market")
                self._ig_close(o, o["units"]); o["ig_closed_late"] = True
        move = (price - o["fill"]) if o["side"] == "BUY" else (o["fill"] - price)
        pnl = round(usd(symbol, move * o["units"], price), 2)
        move_posted = (price - o["posted"]) if o["side"] == "BUY" else (o["posted"] - price)
        rec = {**o, "closed": ts or datetime.now(timezone.utc).isoformat(), "exit": price, "how": how, "pnl": pnl,
               "pips": round(to_pips(symbol, move), 1), "pips_posted": round(to_pips(symbol, move_posted), 1)}
        del ps[pid]; self._sync_open()
        if o.get("test"):
            with (self.dir / "tests.jsonl").open("a") as f:
                f.write(json.dumps({**rec, "how": "TEST · " + how}) + "\n")
            self.note(f"TEST closed {o['side']} {symbol} @ {price:g} · {how} · {pnl:+.2f} (not counted)")
            self.notify(M.test_closed(o, price, how, pnl), o.get("id"))
            return True
        with self.ledger_path.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        self.recount(quiet=True)                      # pnl, wins and losses from the ledger, one score per call
        try:
            total = pnl + sum(r["pnl"] for r in self.ledger() if r.get("part") and r.get("id") == o.get("id"))
            reviewer.settle(self.dir, o, round(total, 2), rec["pips"], how)
        except Exception as e:
            log(f"review settle: {e}")
        self.note(f"closed {o['side']} {symbol} @ {price:g} · {how} · {pnl:+.2f}")
        self.notify(M.closed(o, price, how, pnl, rec["pips"], self.state["pnl"], self.state["wins"], self.state["losses"]), o.get("id"))
        return True


# ---------- live ----------
async def live():
    from telethon import TelegramClient, events
    from telethon.tl import types
    api_id, api_hash, channel = int(os.environ["TG_API_ID"]), os.environ["TG_API_HASH"], os.environ["TG_CHANNEL"]
    if os.environ.get("IG_API_KEY"):
        prices = IGBroker(os.environ["IG_API_KEY"], os.environ["IG_USERNAME"], os.environ["IG_PASSWORD"], os.environ.get("IG_ACCOUNT_TYPE", "DEMO"), os.environ.get("IG_ACCOUNT_NUMBER"))
    elif os.environ.get("OANDA_TOKEN"):
        prices = OandaPrices(os.environ["OANDA_TOKEN"], os.environ["OANDA_ACCOUNT"])
    else:
        prices = YahooPrices()
    broker = prices if isinstance(prices, IGBroker) else None
    if not isinstance(prices, YahooPrices):
        yahoo = YahooPrices()
        if broker:
            broker.reference = yahoo.price
        prices = Feed(prices, yahoo)
    client = TelegramClient(str(DIR / "session"), api_id, api_hash, catch_up=True)   # fetch updates missed while disconnected
    await client.start()
    ent = await client.get_entity(channel)
    notify_to = os.environ.get("TG_NOTIFY", "me")       # "me" = the bot account's Saved Messages; or your @username / user id
    loop = asyncio.get_event_loop()

    holder = {}

    async def send(text, pid=None):
        """Post to the owner; remember which call the message is about so a reply or a reaction to it can act on that call."""
        try:
            m = await client.send_message(notify_to, M.to_html(text), parse_mode="html")
            if holder.get("book"):
                holder["book"].remember_message(m.id, pid) if pid else holder["book"].remember_sent(m.id)
            return m
        except Exception as e:
            log(f"send failed: {e}")

    def notify(text, pid=None):
        b = holder.get("book")
        loop.create_task(send(text, pid or (b.notify_pid if b else None)))

    book = Book(notify=notify, broker=broker)
    holder["book"] = book
    book.html = True; book.live_context = True
    ps = book.state["positions"]
    if ps:
        log("open calls restored: " + ", ".join(f"{p['symbol']} {p['side']} @ {p['fill']:g} sl {p['sl']} deal {p.get('deal_id')}" for p in ps.values()))
    if book.broker and book.state.get("mirror"):
        book.broker.place = True; log("mirror restored: on")
        for o in ps.values():
            s = o["symbol"]
            if not o.get("deal_id"):   # an open paper call that never reached IG: place it now
                o["deal_id"] = book.broker.open(s, o["side"], o["units"], o["sl"], o["tps"][0] if o["tps"] else None); book.save()
                if o["deal_id"] and book._ig_tp(o) != (o["tps"][0] if o["tps"] else None):
                    book.broker.move_stop(s, o["deal_id"], o["sl"], book._ig_tp(o))
                log(f"open {s} call placed on IG: deal {o['deal_id']}" if o["deal_id"] else f"open {s} call NOT placed on IG: {book.broker.last_error}")
                if o["deal_id"]:
                    o.pop("not_counted", None); book.recount(quiet=True); book.save()
                elif not o.get("not_counted"):
                    o["not_counted"] = f"IG did not take it: {book.broker.last_error}"; book.recount(quiet=True); book.save()
                notify(M.H(f"🪞 {M.b('Now on IG')} · {M.esc(M.who(o))}", f"<i>deal</i> {M.code(o['deal_id'])}") if o["deal_id"] else M.H(f"⚠️ {M.b('IG did not take the open call')} · {M.esc(M.who(o))}", M.esc(book.broker.last_error)))

    seen = set()

    reviewing = set()

    async def review_calls(pids):
        """Get the reviewer's verdict on these calls in a thread (10-30 s) and DM it. The channel posts calls in phases
        ("sell now 28", then the stop and target a minute later), so a call with no stop yet is given REVIEW_WAIT seconds
        to receive one first; one judged without a stop is reviewed again when the stop arrives."""
        if not book.review_enabled():
            return
        for pid in pids:
            o = book.state["positions"].get(pid)
            if not o or o.get("test") or pid in reviewing or o.get("source") == "claude":     # it does not review its own calls
                continue
            prev = o.get("review")
            if prev and not (prev.get("partial") and o.get("sl") is not None):
                continue
            reviewing.add(pid)
            try:
                waited = 0
                while o.get("sl") is None and waited < REVIEW_WAIT and pid in book.state["positions"]:
                    await asyncio.sleep(5); waited += 5
                if pid not in book.state["positions"]:
                    continue
                txt = await loop.run_in_executor(None, book.review, o, prices.price)
                if txt:
                    book.save(); notify(M.Html(("🔁 " if prev else "") + txt) if isinstance(txt, M.Html) else ("🔁 " if prev else "") + txt, pid)
            except Exception as e:
                log(f"review failed: {e}"); notify(f"🤖 review failed: {str(e)[:120]}")
            finally:
                reviewing.discard(pid)

    def review_due(before: set) -> set:
        """New calls, plus calls judged without a stop that now have one."""
        ps = book.state["positions"]
        return (set(ps) - before) | {pid for pid, o in ps.items() if (o.get("review") or {}).get("partial") and o.get("sl") is not None}

    def handle(message, force=False):
        if message.id in seen and not force:   # the live handler and the gap check can both see a message; an edit is run again on purpose
            return None
        seen.add(message.id)
        sig = parse(message.raw_text or "", message.id, message.date.astimezone(timezone.utc).isoformat(), getattr(message, "reply_to_msg_id", None))
        if sig.kind == "noise":
            book.record_msg(sig); return sig
        before = set(book.state["positions"])
        book.on_signal(sig, prices.price)
        due = review_due(before)
        if due:
            loop.create_task(review_calls(due))
        return sig

    async def gap_check():
        """Telegram sometimes drops an update without a word (two messages vanished on 10/26): once a minute ask the channel
        for anything newer than the last message recorded and run it through the same handler."""
        last = book.last_msg_id()
        found = []
        async for m in client.iter_messages(ent, min_id=last, reverse=True):
            if m.id not in seen:
                found.append(m)
        for m in found:
            sig = handle(m)
            if sig is not None:
                log(f"gap check: caught message {m.id} [{sig.kind}] {sig.text[:60]}")
                if sig.kind != "noise":
                    notify(M.H(f"🕳 {M.b('Caught a message Telegram skipped')} · {M.esc(sig.kind)}", M.quote(sig.text[:160])))
        return len(found)

    # catch up on what the channel posted while we were down: recent messages are applied, older ones only recorded
    last_id = book.last_msg_id(); missed = []
    try:
        if last_id:
            async for m in client.iter_messages(ent, min_id=last_id, reverse=True):
                missed.append(m)
    except Exception as e:
        log(f"catch-up failed: {e}")
    stale_before = datetime.now(timezone.utc) - timedelta(minutes=CATCH_UP_MIN)
    applied = []
    for m in missed:
        if m.date.astimezone(timezone.utc) < stale_before:
            seen.add(m.id)
            sig = parse(m.raw_text or "", m.id, m.date.astimezone(timezone.utc).isoformat(), getattr(m, "reply_to_msg_id", None))
            book.record_msg(sig)
            if sig.kind != "noise":
                book.note(f"missed while down, too old to act on: [{sig.kind}] {sig.text[:60]}")
        else:
            sig = handle(m)
            if sig and sig.kind != "noise":
                applied.append(f"[{sig.kind}{' ' + sig.symbol if sig.symbol else ''}] {sig.text[:50]}")
    if missed:
        log(f"catch-up: {len(missed)} channel messages since #{last_id}, {len(applied)} acted on")
        if applied:
            notify(M.H(f"⏮ {M.b('Applied what the channel posted while I was down')}", M.quote("\n".join(applied))))

    pos_txt = ("\n📂 open: " + ", ".join(f"{p['side']} {p['symbol']} @ {p['fill']:g}" for p in ps.values())) if ps else ""
    try:
        await client.send_message(notify_to, M.started(getattr(ent, "title", channel), type(prices.main).__name__ if isinstance(prices, Feed) else type(prices).__name__,
                                                       [f"{p['side']} {p['symbol']} @ {p['fill']:g}" for p in ps.values()]), parse_mode="html")
    except Exception as e:
        log(f"startup DM failed: {e}")
    log(f"listening to {getattr(ent, 'title', channel)} · prices from {type(prices.main).__name__ if isinstance(prices, Feed) else type(prices).__name__} · gold {book.oz:g} oz per call")
    book.note("bot up"); book.save()

    @client.on(events.NewMessage(chats=ent))
    async def handler(ev):
        handle(ev.message)

    @client.on(events.MessageEdited(chats=ent))
    async def edited(ev):
        """He edits calls after posting (a typo'd target, a changed stop): re-read the edited message and, if it is an open call, apply it."""
        sig = parse(ev.raw_text or "", ev.message.id, ev.message.date.astimezone(timezone.utc).isoformat(), getattr(ev.message, "reply_to_msg_id", None))
        o = book.position_for_msg(ev.message.id)
        if sig.kind == "entry" and not o:
            fresh = datetime.now(timezone.utc) - ev.message.date.astimezone(timezone.utc) < timedelta(minutes=CATCH_UP_MIN)
            if fresh and book.edit_is_new_call(sig):     # a typo'd call fixed by editing, never traded before: take the corrected one
                book.note(f"edited into a call: {sig.text[:60]}"); handle(ev.message, force=True)
            return
        if sig.kind != "entry" and not o:
            # a follow-up edited into something new ("امن دخولك" became "امن دخولك علي 4059"): run it if it changed and is fresh
            fresh = datetime.now(timezone.utc) - ev.message.date.astimezone(timezone.utc) < timedelta(minutes=CATCH_UP_MIN)
            if fresh and sig.kind != "noise" and book.is_new_version(sig):
                book.note(f"edited follow-up: {sig.text[:60]}"); handle(ev.message, force=True)
            return
        if sig.kind != "entry" or not o:
            return
        changed = []
        good = [t for t in sig.tps if (t > sig.entry) == (sig.side == "BUY")]
        if sig.sl and sig.sl != o["sl"] and (sig.sl < sig.entry) == (sig.side == "BUY"):
            o["moves"].append({"ts": sig.ts, "sl": sig.sl, "from": o["sl"], "edit": True}); changed.append(f"stop {o['sl']} → {sig.sl}"); o["sl"] = sig.sl
        if good and good != o["tps"]:
            changed.append(f"targets {o['tps']} → {good}"); o["tps"] = good
        if changed:
            if book.broker:
                book._ig_move(o, o["sl"], book._ig_tp(o))
            book.note(f"{o['symbol']} call edited: " + ", ".join(changed)); book.save()
            notify(M.H(f"✏️ {M.b('Call edited by the channel')} · {M.title(o)}", M.esc(" · ".join(changed)), *M.levels(o)), o["id"])

    owner = None
    try:
        owner = await client.get_entity(notify_to)
    except Exception as e:
        log(f"owner lookup failed ({notify_to}): {e}")

    @client.on(events.NewMessage(incoming=True))
    async def commands(ev):
        if ev.is_private and owner is not None and ev.sender_id == owner.id:
            text = (ev.raw_text or "").strip().lower()
            if text in ("clear", "clean"):
                # delete everything the bot has sent in this chat (Telegram lets a sender delete only its own messages here)
                n = 0
                async for m in client.iter_messages(owner, from_user="me"):
                    try:
                        await m.delete(); n += 1
                    except Exception:
                        pass
                try:
                    await ev.delete()   # the "clear" command itself, if Telegram allows it
                except Exception:
                    pass
                await client.send_message(owner, f"🧹 cleared {n} of my messages", parse_mode="html")
                return
            pid = book.pid_for_message(getattr(ev.message, "reply_to_msg_id", None))   # a reply to one of my messages about a call
            if text.split()[:1] and text.split()[0] in ("signal", "sig"):            # ask Claude for a call of its own; nothing opens until "go" or 👍
                words = text.split()
                symbol = words[1].upper() if len(words) > 1 and words[1].upper() in INSTRUMENTS else DEFAULT
                await ev.reply(f"🤖 looking at {symbol}: prices, the dollar, yields, the calendar and today's news… up to a minute", parse_mode="html")
                try:
                    prop, txt = await loop.run_in_executor(None, book.propose, symbol, prices.price)
                    m = await send(txt, prop)
                except Exception as e:
                    log(f"signal failed: {e}"); await ev.reply(M.to_html(f"🤖 signal failed: {str(e)[:160]}"), parse_mode="html")
                return
            if text == "review":                     # on demand, for the replied-to call or the latest; blocking work goes to a thread
                o = book.state["positions"].get(pid) if pid else book._latest()
                if not o:
                    await ev.reply("nothing open to review", parse_mode="html"); return
                if not reviewer.api_key(book.dir):
                    await ev.reply("no key: put it in ANTHROPIC_API_KEY or data/telegram/anthropic.key", parse_mode="html"); return
                await ev.reply("🤖 asking…", parse_mode="html")
                try:
                    txt = await loop.run_in_executor(None, book.review, o, prices.price); book.save()
                    r = await ev.reply(M.to_html(txt or "no verdict"), parse_mode="html"); book.remember_message(r.id, o["id"])
                except Exception as e:
                    await ev.reply(M.to_html(f"🤖 review failed: {str(e)[:160]}"), parse_mode="html")
                return
            before = set(book.state["positions"])
            reply = book.command(ev.raw_text or "", prices.price, pid)
            r = await ev.reply(M.to_html(reply), parse_mode="html")
            if r is not None:
                book.remember_message(r.id, pid) if pid else book.remember_sent(r.id)
            due = review_due(before)                  # "call ..." opened something, or "sl ..." completed a call: review it
            if due:
                loop.create_task(review_calls(due))



    async def on_reaction(msg_id: int, emojis: list, via: str):
        """The owner reacted to one of my messages: 👎 close that call · 👌 stop to entry · 🤔 ask the reviewer · 👀 where it stands."""
        log(f"reaction ({via}): message {msg_id} · {' '.join(e or '?' for e in emojis) or 'cleared'}")
        age = book.message_age(msg_id)
        if age is None or age > REACTION_MAX_AGE:    # a phone opening the chat replays every old reaction (11/24: 20 commands in one second)
            if any(M.REACTIONS.get(e) or e == "👍" for e in emojis):
                log(f"reaction on an old message ({'unknown' if age is None else f'{age / 3600:.1f} h'}) ignored")
            return
        pid = book.pid_for_message(msg_id)
        if not pid and any(M.REACTIONS.get(e) for e in emojis):
            open_ids = [k for k, o in book.state["positions"].items() if (o.get("opened") or "") <= (book.state.get("sent_ts", {}).get(str(msg_id)) or "")]
            if len(open_ids) == 1:                   # a general message (status, ledger...) sent while one call was open: that call is meant
                pid = open_ids[0]
            elif book.reacted_once(msg_id, "hint"):
                await send("nothing open" if not open_ids else "several calls are open: react on one call's own message, or use its tag, like close " + M.tag(book.state["positions"][open_ids[-1]]))
        if not pid:
            return
        if pid.startswith("prop:"):                      # a signal from Claude: 👍 takes it, 👎 drops it
            for emo in emojis:
                if emo in ("👍", "👎") and book.reacted_once(msg_id, emo):
                    log(f"reaction {emo} on signal {pid}")
                    await send(book.command("go" if emo == "👍" else "no", prices.price, pid))
            return
        for emo in emojis:
            action = M.REACTIONS.get(emo)
            if not action or not book.reacted_once(msg_id, emo):
                continue
            log(f"reaction {emo} on message {msg_id} -> {action} {pid}")
            if action == "review":
                o = book.state["positions"].get(pid)
                if not o:
                    log(f"review reaction on closed call {pid}: ignored"); continue
                await send("🤖 asking…")
                txt = await loop.run_in_executor(None, book.review, o, prices.price); book.save()
                await send(txt or "no verdict", pid)
            else:
                await send(book.command(action, prices.price, pid), pid)

    def emojis_of(reactions) -> list:
        return [getattr(c.reaction, "emoticon", None) for c in (getattr(reactions, "results", None) or [])]

    @client.on(events.Raw(types.UpdateMessageReactions))
    async def reactions_raw(update):
        try:
            if owner is not None and getattr(update.peer, "user_id", None) == owner.id:
                await on_reaction(update.msg_id, emojis_of(update.reactions), "reactions update")
        except Exception as e:
            log(f"reaction: {e}")

    @client.on(events.MessageEdited(outgoing=True))
    async def reactions_edit(ev):
        """In a private chat Telegram reports a reaction as an edit of the message it sits on."""
        try:
            if owner is not None and ev.is_private and ev.chat_id == owner.id and getattr(ev.message, "reactions", None) is not None:
                await on_reaction(ev.message.id, emojis_of(ev.message.reactions), "edit")
        except Exception as e:
            log(f"reaction: {e}")

    last_watch = 0.0; last_gap = time.time()

    async def ticker():
        nonlocal last_watch, last_gap
        while True:
            try:
                book.on_tick(prices.price)
                if time.time() - last_gap >= 60:
                    last_gap = time.time()
                    try:
                        await gap_check()
                    except Exception as e:
                        log(f"gap check: {e}")
                w = book.state.get("watch_sec") or 0
                if w and book.state["positions"] and time.time() - last_watch >= w:
                    for txt, pid in book.watch_messages(prices.price):
                        notify(txt, pid)
                    last_watch = time.time()
                book.state["updated"] = datetime.now(DUBAI).isoformat(); book.save()
            except Exception as e:
                log(f"tick: {e}")
            await asyncio.sleep(5)

    await asyncio.gather(client.run_until_disconnected(), ticker())


def replay(path: str):
    """Messages separated by blank lines, each optionally prefixed '[2026-10-21 07:09] '. Prices from Yahoo's day."""
    book = Book(DIR / "replay"); prices = YahooPrices()
    for block in Path(path).read_text().split("\n\n"):
        if block.strip():
            sig = parse(block); print(sig.kind, sig.symbol, sig.side, sig.entry, sig.sl, sig.tps); book.on_signal(sig, prices.price)
    print(book.state)


if __name__ == "__main__":
    import sys
    if sys.argv[1:] and sys.argv[1] == "replay":
        replay(sys.argv[2])
    else:
        asyncio.run(live())

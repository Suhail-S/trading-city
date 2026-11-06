"""Every instrument the signal channel might call, and how we price, size and score each one.

Gold is the default: a call that names no instrument is a gold call (it is a gold channel). Anything
else must be named in the message (BTCUSD, EURUSD, US30 ...). A named instrument we do not know is
refused by the book rather than guessed at, which is what turned one BTCUSD call into a 762k "gold" win.

    pip    one pip in price units (gold 0.1, BTC 1, EURUSD 0.0001)
    unit   what the paper size counts (oz, BTC, units, barrels, index points)
    size   default paper size in units; "size BTCUSD 0.5" in Telegram overrides it
    band   percent: a call's entry and stop must sit this close to the live price or it is not that market
    quote  the currency the price is in; P&L is converted to USD when it is not
    yahoo / oanda / ig / search   where to get a price (IG epics are tried in order, then IG's search)
    ig_scale   IG points per price unit: IG quotes EUR/USD 1.1210 as 11210, silver $54.09 as 5409 (cents), oil in
               cents; levels sent to IG are multiplied by it, quotes divided. Checked against Yahoo on first use.
"""
from __future__ import annotations

import re

DEFAULT = "XAUUSD"

INSTRUMENTS = {
    "XAUUSD": {"aliases": r"XAU\s*USD|XAU|GOLD|(?:ال)?[ذظد]هب", "pip": 0.1, "unit": "oz", "size": 1.0, "band": 3, "emoji": "🥇",
               "yahoo": "GC=F", "oanda": "XAU_USD", "ig": ["CS.D.CFDGOLD.CFDGC.IP"], "ig_scale": 1, "search": "Spot Gold"},
    "XAGUSD": {"aliases": r"XAG\s*USD|XAG|SILVER|الفضة|فضة", "pip": 0.01, "unit": "oz", "size": 100.0, "band": 4, "emoji": "🥈",
               "yahoo": "SI=F", "oanda": "XAG_USD", "ig": ["CS.D.CFDSILVER.CFDSI.IP"], "ig_scale": 100, "search": "Spot Silver"},
    "BTCUSD": {"aliases": r"BTC\s*USD|BTC|BITCOIN|بيتكوين|بتكوين", "pip": 1.0, "unit": "BTC", "size": 0.1, "band": 5, "emoji": "₿",
               "yahoo": "BTC-USD", "oanda": "BTC_USD", "ig": ["CS.D.BITCOIN.CFD.IP"], "ig_scale": 1, "search": "Bitcoin"},
    "ETHUSD": {"aliases": r"ETH\s*USD|ETH|ETHEREUM|ايثيريوم|إيثريوم", "pip": 0.1, "unit": "ETH", "size": 1.0, "band": 5, "emoji": "Ξ",
               "yahoo": "ETH-USD", "oanda": "ETH_USD", "ig": ["CS.D.ETHUSD.CFD.IP"], "ig_scale": 1, "search": "Ether"},
    "EURUSD": {"aliases": r"EUR\s*USD|اليورو", "pip": 0.0001, "unit": "units", "size": 10000.0, "band": 2, "emoji": "💶",
               "yahoo": "EURUSD=X", "oanda": "EUR_USD", "ig": ["CS.D.EURUSD.CFD.IP"], "ig_scale": 10000, "search": "EUR/USD"},
    "GBPUSD": {"aliases": r"GBP\s*USD|الباوند|الاسترليني|الإسترليني", "pip": 0.0001, "unit": "units", "size": 10000.0, "band": 2, "emoji": "💷",
               "yahoo": "GBPUSD=X", "oanda": "GBP_USD", "ig": ["CS.D.GBPUSD.CFD.IP"], "ig_scale": 10000, "search": "GBP/USD"},
    "AUDUSD": {"aliases": r"AUD\s*USD", "pip": 0.0001, "unit": "units", "size": 10000.0, "band": 2, "emoji": "💱",
               "yahoo": "AUDUSD=X", "oanda": "AUD_USD", "ig": ["CS.D.AUDUSD.CFD.IP"], "ig_scale": 10000, "search": "AUD/USD"},
    "NZDUSD": {"aliases": r"NZD\s*USD", "pip": 0.0001, "unit": "units", "size": 10000.0, "band": 2, "emoji": "💱",
               "yahoo": "NZDUSD=X", "oanda": "NZD_USD", "ig": ["CS.D.NZDUSD.CFD.IP"], "ig_scale": 10000, "search": "NZD/USD"},
    "USDJPY": {"aliases": r"USD\s*JPY|الين", "pip": 0.01, "unit": "units", "size": 10000.0, "band": 2, "emoji": "💴", "quote": "JPY",
               "yahoo": "JPY=X", "oanda": "USD_JPY", "ig": ["CS.D.USDJPY.CFD.IP"], "ig_scale": 100, "search": "USD/JPY"},
    "USDCAD": {"aliases": r"USD\s*CAD", "pip": 0.0001, "unit": "units", "size": 10000.0, "band": 2, "emoji": "💱", "quote": "CAD",
               "yahoo": "CAD=X", "oanda": "USD_CAD", "ig": ["CS.D.USDCAD.CFD.IP"], "ig_scale": 10000, "search": "USD/CAD"},
    "USDCHF": {"aliases": r"USD\s*CHF", "pip": 0.0001, "unit": "units", "size": 10000.0, "band": 2, "emoji": "💱", "quote": "CHF",
               "yahoo": "CHF=X", "oanda": "USD_CHF", "ig": ["CS.D.USDCHF.CFD.IP"], "ig_scale": 10000, "search": "USD/CHF"},
    "GBPJPY": {"aliases": r"GBP\s*JPY", "pip": 0.01, "unit": "units", "size": 10000.0, "band": 2, "emoji": "💱", "quote": "JPY",
               "yahoo": "GBPJPY=X", "oanda": "GBP_JPY", "ig": ["CS.D.GBPJPY.CFD.IP"], "ig_scale": 100, "search": "GBP/JPY"},
    "EURJPY": {"aliases": r"EUR\s*JPY", "pip": 0.01, "unit": "units", "size": 10000.0, "band": 2, "emoji": "💱", "quote": "JPY",
               "yahoo": "EURJPY=X", "oanda": "EUR_JPY", "ig": ["CS.D.EURJPY.CFD.IP"], "ig_scale": 100, "search": "EUR/JPY"},
    "USOIL": {"aliases": r"US\s*OIL|WTI|CRUDE|OIL|النفط|نفط|البترول", "pip": 0.01, "unit": "bbl", "size": 100.0, "band": 5, "emoji": "🛢",
              "yahoo": "CL=F", "oanda": "WTICO_USD", "ig": ["CC.D.CL.UNC.IP", "CC.D.CL.USS.IP"], "ig_scale": 100, "search": "Oil - US Crude"},
    "US30": {"aliases": r"US\s*30|DOW\s*JONES|DOW|DJ\s*30|WALL\s*STREET|الداو", "pip": 1.0, "unit": "pts", "size": 1.0, "band": 3, "emoji": "📊",
             "yahoo": "^DJI", "oanda": "US30_USD", "ig": ["IX.D.DOW.IFD.IP"], "ig_scale": 1, "search": "Wall Street"},
    "NAS100": {"aliases": r"NAS\s*100|NASDAQ|USTEC|US\s*100|US\s*TECH|NDX|NAS|الناسداك|ناسداك", "pip": 1.0, "unit": "pts", "size": 1.0, "band": 3, "emoji": "📊",
               "yahoo": "^NDX", "oanda": "NAS100_USD", "ig": ["IX.D.NASDAQ.IFD.IP"], "ig_scale": 1, "search": "US Tech 100"},
    "SPX500": {"aliases": r"SPX\s*500|SPX|US\s*500|S&P\s*500|S&P|SP\s*500", "pip": 1.0, "unit": "pts", "size": 1.0, "band": 3, "emoji": "📊",
               "yahoo": "^GSPC", "oanda": "SPX500_USD", "ig": ["IX.D.SPTRD.IFD.IP"], "ig_scale": 1, "search": "US 500"},
    "GER40": {"aliases": r"GER\s*40|GER\s*30|DAX|DE\s*40|الداكس", "pip": 1.0, "unit": "pts", "size": 1.0, "band": 3, "emoji": "📊", "quote": "EUR",
              "yahoo": "^GDAXI", "oanda": "DE30_EUR", "ig": ["IX.D.DAX.IFD.IP"], "ig_scale": 1, "search": "Germany 40"},
}

_ALIAS = {s: re.compile(r"(?<!\w)#?(?:" + d["aliases"] + r")(?!\w)", re.I) for s, d in INSTRUMENTS.items()}
_KEYWORDS = {"BUY", "SELL", "NOW", "LONG", "SHORT", "TP", "SL", "STOP", "DONE", "CLOSE", "RUNNING", "SIGNAL", "ENTRY", "LIMIT", "MARKET", "FREE", "VIP"}
_LEADING = re.compile(r"^\W*([A-Za-z]{3,8}(?:\s?[A-Za-z]{3})?)\W+(?:BUY|SELL|شراء|بيع)\b", re.I)


def info(symbol: str) -> dict:
    return INSTRUMENTS.get(symbol) or INSTRUMENTS[DEFAULT]


def detect(text: str) -> str | None:
    """The instrument a message names, or None. When several appear, the one named first wins."""
    hits = [(m.start(), i, s) for i, (s, rx) in enumerate(_ALIAS.items()) for m in [rx.search(text)] if m]
    return min(hits)[2] if hits else None


def unknown(text: str) -> str | None:
    """'LTCUSD BUY NOW ...': a message that leads with an instrument-looking word we do not know -> that word, else None."""
    m = _LEADING.match(text)
    if not m:
        return None
    word = re.sub(r"\s+", "", m.group(1)).upper()
    return None if word in _KEYWORDS or len(word) < 3 else word


def pips(symbol: str, move: float) -> float:
    return move / info(symbol)["pip"]


def usd(symbol: str, amount: float, price: float | None) -> float:
    """A P&L in the instrument's quote currency -> USD (USD/JPY, USD/CAD, USD/CHF divide by the rate; others are taken as is)."""
    q = info(symbol).get("quote", "USD")
    if q != "USD" and symbol.startswith("USD") and price:
        return amount / price
    return amount

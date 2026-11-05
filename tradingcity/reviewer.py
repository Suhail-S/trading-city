"""A second opinion on every call, from Claude. It never trades.

When the book opens a call, the reviewer gathers what a careful trader would look at before following it (where the
entry sits in the recent range, the stop against the hourly ATR, the session, the channel's recent record) and asks
Claude for a verdict: agree / disagree / unsure, a confidence, one plain-language reason. The verdict is DM'd and
stored with the call; when the call closes the outcome is written next to it, so after a few dozen calls `reviews`
shows whether the verdicts were worth anything. That decides whether the model is ever promoted from reviewer to trader.

Key: ANTHROPIC_API_KEY in the environment, or the file <data dir>/anthropic.key (lets you add a key without recreating
the container). Model: TG_REVIEW_MODEL (default claude-opus-5-5). Each review is one request of ~2k input tokens.
"""
from __future__ import annotations

import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from .instruments import info, pips as to_pips

MODEL = os.environ.get("TG_REVIEW_MODEL", "claude-opus-5-5")
DUBAI = ZoneInfo("Asia/Dubai")

SYSTEM = """You are the second opinion on a gold and forex signal channel. A paper-trading bot follows the channel's calls
automatically and shows you each call as it is taken, with the market context it can see. You do not trade and you do not
predict the future. You judge whether this particular call is a reasonable trade to follow right now, the way a careful,
plain-spoken desk trader would, and you say so in two or three short sentences a non-trader understands.

Weigh: where the entry sits in the last 24 hours' range and the day's range (chasing a move that already ran is a common
reason the channel's calls fail); the stop distance against the hourly ATR (a stop inside normal noise gets hit for no
reason; a stop far wider than the targets is bad odds); the first target against the stop (reward to risk); the time of
day and session; and the channel's recent record, including whether its calls on this side have been working. If the
context lacks something important, say so in one clause and lower your confidence rather than guessing. Never invent
prices, news or events that are not in the context.

Wider context, when present. higher_timeframe: yesterday's high, low and close and the one- and two-week extremes are
levels price reacts to; a sell just under a multi-day high, or a buy into one, deserves a clause. macro: gold usually
falls when the dollar index and the US 10-year yield rise together and rises when they fall; a call that fights a clear
move in both over the last day is weaker, one that goes with it is stronger; small moves mean nothing. calendar: a
high-impact US release inside the next hour or so makes any stop a coin toss, so say so and lower confidence; one that
just printed explains a sharp move. These are background, not triggers: the entry, the stop and the record still decide.

The channel often posts a call in phases: a short "sell now 28" first, then the stop and targets a minute or two later.
The bot waits for those details before asking you. If call.details says the stop or target is still missing, the channel
simply has not posted it yet: mention it in one short clause at most, judge the entry on its own merits (where it sits in
the range, the trend, the session, the record), and if you would follow it, put the stop and target you would use in
better_stop / better_target. Do not treat a missing stop as a reason to disagree by itself.

Answer with the JSON object requested. verdict: "agree" means you would take this call as posted; "disagree" means you
would skip it; "unsure" means the evidence is mixed. confidence is 0-100. better_stop / better_target are price levels
only when you would clearly change them, else null."""

SCHEMA = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": ["agree", "disagree", "unsure"]},
        "confidence": {"type": "integer", "description": "0 to 100"},
        "reason": {"type": "string", "description": "two or three short sentences"},
        "risks": {"type": "array", "items": {"type": "string"}, "description": "up to three short phrases"},
        "better_stop": {"type": ["number", "null"]},
        "better_target": {"type": ["number", "null"]},
    },
    "required": ["verdict", "confidence", "reason", "risks", "better_stop", "better_target"],
    "additionalProperties": False,
}


def api_key(data_dir: Path | None = None) -> str | None:
    k = os.environ.get("ANTHROPIC_API_KEY")
    if k:
        return k.strip()
    for d in filter(None, [data_dir, Path(os.environ.get("TG_DIR", "data/telegram"))]):
        f = Path(d) / "anthropic.key"
        try:
            k = f.read_text().strip() if f.exists() else ""
        except OSError:                      # unreadable (another user's file): same as absent
            k = ""
        if k:
            return k
    return None


# ---------- context ----------
def _candles(broker, symbol: str, resolution: str, n: int) -> list[dict]:
    """IG candles as [{t, o, h, l, c}] oldest first, mid prices in price units. Empty when IG is not there."""
    if not broker or not getattr(broker, "ig", None):
        return []
    m = broker.market(symbol)
    if not m:
        return []
    try:
        r = broker.ig.fetch_historical_prices_by_epic(m["epic"], resolution=resolution, numpoints=n)
        df = r["prices"]
        out = []
        for ts, row in df.iterrows():
            out.append({"t": str(ts)[:16],
                        "o": (row[("bid", "Open")] + row[("ask", "Open")]) / 2 / m["scale"], "h": (row[("bid", "High")] + row[("ask", "High")]) / 2 / m["scale"],
                        "l": (row[("bid", "Low")] + row[("ask", "Low")]) / 2 / m["scale"], "c": (row[("bid", "Close")] + row[("ask", "Close")]) / 2 / m["scale"]})
        return out
    except Exception:
        return []


def _get_json(url: str, timeout: int = 12):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def _yahoo_hourly(ticker: str) -> list[tuple[int, float]]:
    """(unix seconds, close) for the last five days of hourly bars, oldest first."""
    d = _get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?interval=1h&range=5d")["chart"]["result"][0]
    return [(t, c) for t, c in zip(d["timestamp"], d["indicators"]["quote"][0]["close"]) if c]


def _ago(series: list[tuple[int, float]], hours: float) -> float | None:
    """The close nearest to `hours` before the last bar."""
    if not series:
        return None
    want = series[-1][0] - hours * 3600
    return min(series, key=lambda x: abs(x[0] - want))[1]


def macro() -> dict:
    """The two things gold trades against: the dollar index and the US 10-year yield, now and over the last day."""
    out = {}
    try:
        dx = _yahoo_hourly("DX-Y.NYB"); now = dx[-1][1]; d3, d24 = _ago(dx, 3), _ago(dx, 24)
        out["dollar_index"] = {"now": round(now, 3), "change_3h_pct": round(100 * (now / d3 - 1), 2), "change_24h_pct": round(100 * (now / d24 - 1), 2),
                               "five_day_range": [round(min(c for _, c in dx), 2), round(max(c for _, c in dx), 2)]}
    except Exception as e:
        out["dollar_index"] = {"unavailable": str(e)[:60]}
    try:
        ty = _yahoo_hourly("^TNX"); now = ty[-1][1]; d24 = _ago(ty, 24)
        out["us_10y_yield"] = {"now_pct": round(now, 3), "change_24h_bp": round((now - d24) * 100, 1), "five_day_range": [round(min(c for _, c in ty), 3), round(max(c for _, c in ty), 3)]}
    except Exception as e:
        out["us_10y_yield"] = {"unavailable": str(e)[:60]}
    return out


CAL_URL = "https://nfs.faireconomy.media/ff_calendar_thisweek.json"


def calendar_events(data_dir: Path | None, now: datetime | None = None, fetch=None) -> dict:
    """This week's economic calendar (cached on disk for four hours): US high- and medium-impact releases from three
    hours ago to a day ahead, and how far away the next high-impact one is."""
    now = now or datetime.now(timezone.utc)
    cache = Path(data_dir or ".") / "ff_calendar.json"
    events = None
    try:
        if cache.exists() and time.time() - cache.stat().st_mtime < 4 * 3600:
            events = json.loads(cache.read_text())
    except Exception:
        events = None
    if events is None:
        try:
            events = (fetch or _get_json)(CAL_URL)
            try:
                cache.write_text(json.dumps(events))
            except OSError:
                pass
        except Exception as e:
            try:
                events = json.loads(cache.read_text())           # a stale copy beats none
            except Exception:
                return {"unavailable": str(e)[:60]}
    rows = []
    for e in events:
        if e.get("country") != "USD" or e.get("impact") not in ("High", "Medium"):
            continue
        try:
            when = datetime.fromisoformat(e["date"]).astimezone(timezone.utc)
        except Exception:
            continue
        mins = round((when - now).total_seconds() / 60)
        if -180 <= mins <= 24 * 60:
            rows.append({"title": e["title"], "impact": e["impact"].lower(), "dubai_time": when.astimezone(DUBAI).strftime("%a %H:%M"), "minutes_from_now": mins,
                         "forecast": e.get("forecast") or None, "previous": e.get("previous") or None})
    rows.sort(key=lambda r: r["minutes_from_now"])
    ahead = [r["minutes_from_now"] for r in rows if r["impact"] == "high" and r["minutes_from_now"] >= 0]
    return {"us_events_3h_back_to_24h_ahead": rows, "next_high_impact_in_minutes": min(ahead) if ahead else None}


def _atr(candles: list[dict], n: int = 14) -> float | None:
    if len(candles) < 2:
        return None
    trs = []
    for a, b in zip(candles, candles[1:]):
        trs.append(max(b["h"] - b["l"], abs(b["h"] - a["c"]), abs(b["l"] - a["c"])))
    trs = trs[-n:]
    return sum(trs) / len(trs) if trs else None


def channel_record(ledger: list[dict], symbol: str, side: str, n: int = 25) -> dict:
    """The channel's last n closed calls on this instrument, as a human would summarise them."""
    rows = [r for r in ledger if r.get("symbol", "XAUUSD") == symbol and not r.get("part")][-n:]
    if not rows:
        return {"closed_calls": 0}
    wins = [r for r in rows if r["pnl"] > 0]
    same = [r for r in rows if r["side"] == side]
    def pips_of(r): return r.get("pips", 0)
    return {
        "closed_calls": len(rows), "wins": len(wins), "losses": len(rows) - len(wins),
        "avg_pips": round(sum(pips_of(r) for r in rows) / len(rows), 1),
        "this_side": {"calls": len(same), "wins": sum(1 for r in same if r["pnl"] > 0), "avg_pips": round(sum(pips_of(r) for r in same) / len(same), 1) if same else None},
        "last_5": [{"side": r["side"], "pips": round(pips_of(r)), "how": r["how"]} for r in rows[-5:]],
        "exits": {k: sum(1 for r in rows if r["how"].startswith(k)) for k in ("target", "stop", "channel said", "new call", "closed by hand")},
    }


def market_sections(symbol: str, price: float | None, broker=None, now: datetime | None = None, live: bool = False, data_dir: Path | None = None) -> tuple[dict, float | None]:
    """What the market looks like right now, from IG candles and (live) the web: (sections, hourly ATR in price units)."""
    now = now or datetime.now(timezone.utc)
    out = {"now": {"utc": now.strftime("%Y-%m-%d %H:%M"), "dubai": now.astimezone(DUBAI).strftime("%H:%M"), "weekday": now.strftime("%A"),
                   "session": "asia" if now.hour < 7 else ("london" if now.hour < 12 else ("london+newyork" if now.hour < 16 else ("newyork" if now.hour < 21 else "late")))},
           "price_now": price}
    hourly = _candles(broker, symbol, "H", 48)
    five = _candles(broker, symbol, "5Min", 36)
    daily = _candles(broker, symbol, "D", 15)
    atr = _atr(hourly) if hourly else None
    if hourly:
        hi = max(c["h"] for c in hourly[-24:]); lo = min(c["l"] for c in hourly[-24:])
        today = [c for c in hourly if c["t"][:10] == hourly[-1]["t"][:10]]
        closes = [c["c"] for c in hourly]
        out["market"] = {
            "last_24h": {"high": round(hi, 2), "low": round(lo, 2), "range_pips": round(to_pips(symbol, hi - lo)),
                         "price_position_pct": round(100 * (price - lo) / (hi - lo)) if price and hi > lo else None},
            "today": {"high": round(max(c["h"] for c in today), 2), "low": round(min(c["l"] for c in today), 2)} if today else None,
            "hourly_atr_pips": round(to_pips(symbol, atr)) if atr else None,
            "trend_20h": "up" if price and len(closes) >= 20 and price > sum(closes[-20:]) / 20 else ("down" if price and len(closes) >= 20 else None),
            "last_6_hours": [{"t": c["t"][11:16], "o": round(c["o"], 2), "h": round(c["h"], 2), "l": round(c["l"], 2), "c": round(c["c"], 2)} for c in hourly[-6:]],
        }
    if five:
        out["last_3_hours_5min"] = [[c["t"][11:16], round(c["h"], 2), round(c["l"], 2), round(c["c"], 2)] for c in five[-36:]]
    if len(daily) >= 3:
        done = daily[:-1]                                # the last bar is today, still forming
        y = done[-1]; wk = done[-5:]; two = done[-10:]
        out["higher_timeframe"] = {
            "yesterday": {"high": round(y["h"], 2), "low": round(y["l"], 2), "close": round(y["c"], 2)},
            "last_5_days": {"high": round(max(c["h"] for c in wk), 2), "low": round(min(c["l"] for c in wk), 2)},
            "last_10_days": {"high": round(max(c["h"] for c in two), 2), "low": round(min(c["l"] for c in two), 2)},
            "daily_closes": [[c["t"][5:10], round(c["c"], 2)] for c in done[-10:]],
            "avg_daily_range_pips": round(to_pips(symbol, sum(c["h"] - c["l"] for c in wk) / len(wk))),
        }
        if price:
            out["higher_timeframe"]["price_vs_yesterday_close_pips"] = round(to_pips(symbol, price - y["c"]))
    if live:
        if symbol in ("XAUUSD", "XAGUSD") or symbol.endswith("USD") or symbol.startswith("USD"):
            out["macro"] = macro()
        out["calendar"] = calendar_events(data_dir, now)
    return out, atr


def build_context(o: dict, price: float | None, ledger: list[dict], broker=None, now: datetime | None = None, live: bool = False, data_dir: Path | None = None) -> dict:
    """Everything the reviewer is told about one call. Pure data: numbers the bot can see, nothing guessed.
    live=True also fetches the dollar index, the 10-year yield and the economic calendar from the web."""
    symbol, side = o["symbol"], o["side"]
    sections, atr = market_sections(symbol, price, broker, now, live, data_dir)
    ctx = {
        "call": {"symbol": symbol, "side": side, "posted_entry": o["posted"], "our_fill": o["fill"], "stop": o["sl"], "targets": o["tps"],
                 "size": f"{o['units']:g} {info(symbol)['unit']}", "channel_text": (o.get("text") or "")[:200], "at_market": bool(o.get("market")),
                 "details": "complete" if o["sl"] and o["tps"] else ("stop posted, target not yet" if o["sl"] else ("target posted, stop not yet" if o["tps"] else "stop and target not posted yet"))},
        "now": sections.pop("now"), "price_now": sections.pop("price_now"),
    }
    if price:
        d = {}
        if o["sl"]:
            d["stop_pips"] = round(to_pips(symbol, abs(price - o["sl"])))
        if o["tps"]:
            d["target1_pips"] = round(to_pips(symbol, abs(o["tps"][0] - price)))
            if o["sl"]:
                risk = abs(o["fill"] - o["sl"]); d["reward_to_risk_t1"] = round(abs(o["tps"][0] - o["fill"]) / risk, 2) if risk else None
        d["fill_vs_posted_pips"] = round(to_pips(symbol, (o["fill"] - o["posted"]) if side == "BUY" else (o["posted"] - o["fill"])))
        ctx["distances"] = d
    ctx.update(sections)
    if "market" in ctx:
        ctx["market"]["stop_in_atr"] = round(abs(o["fill"] - o["sl"]) / atr, 2) if atr and o["sl"] else None
    ctx["channel_record"] = channel_record(ledger, symbol, side)
    return ctx


def signal_context(symbol: str, price: float | None, ledger: list[dict], broker=None, now: datetime | None = None, live: bool = False, data_dir: Path | None = None,
                   open_calls: list | None = None, news: str = "") -> dict:
    """What Claude is told when asked to propose a call of its own."""
    sections, _ = market_sections(symbol, price, broker, now, live, data_dir)
    rec = channel_record(ledger, symbol, "BUY")
    if rec.get("closed_calls"):
        rec["buys"] = rec.pop("this_side"); rec["sells"] = channel_record(ledger, symbol, "SELL")["this_side"]
    own = [r for r in ledger if r.get("source") == "claude" and r.get("symbol", "XAUUSD") == symbol and not r.get("part")]
    ctx = {"instrument": {"symbol": symbol, "unit": info(symbol)["unit"], "pip": info(symbol)["pip"], "typical_spread_pips": 3 if symbol == "XAUUSD" else None}}
    ctx.update(sections)
    ctx["open_calls"] = open_calls or []
    ctx["signal_channel_record"] = rec
    ctx["your_past_signals"] = {"taken": len(own), "wins": sum(1 for r in own if r["pnl"] > 0), "avg_pips": round(sum(r.get("pips", 0) for r in own) / len(own), 1) if own else None,
                                "last_5": [{"side": r["side"], "pips": round(r.get("pips", 0)), "how": r["how"]} for r in own[-5:]]}
    ctx["news_digest"] = news or "not available"
    return ctx


# ---------- the call to Claude ----------
def _sdk():
    """The anthropic SDK. When the image lacks it, a copy installed with `pip install --target <data dir>/pylibs anthropic`
    (the data folder is bind-mounted, so it survives container recreates and needs no image build) is used."""
    try:
        import anthropic
        return anthropic
    except ModuleNotFoundError:
        import sys
        for d in filter(None, [Path(os.environ.get("TG_DIR", "data/telegram")).parent / "pylibs", Path("data/pylibs")]):
            if d.exists() and str(d) not in sys.path:
                sys.path.append(str(d))
        import anthropic
        return anthropic


def ask(ctx: dict, key: str, model: str = MODEL) -> dict:
    """One request; returns the verdict dict plus model, tokens and seconds. Raises on a hard failure."""
    anthropic = _sdk()
    client = anthropic.Anthropic(api_key=key)
    user = "Review this call. Context (JSON):\n" + json.dumps(ctx, ensure_ascii=False, default=str)
    t0 = time.time()
    kwargs = dict(model=model, max_tokens=4000, system=SYSTEM, messages=[{"role": "user", "content": user}],
                  output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}})
    try:
        resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
    except anthropic.BadRequestError:
        resp = client.messages.create(**kwargs)      # an account or model without the fallback feature: plain request
    if resp.stop_reason == "refusal":
        return {"verdict": "unsure", "confidence": 0, "reason": "the model declined to review this call", "risks": [], "better_stop": None, "better_target": None,
                "model": resp.model, "tokens_in": resp.usage.input_tokens, "tokens_out": resp.usage.output_tokens, "seconds": round(time.time() - t0, 1)}
    text = next(b.text for b in resp.content if b.type == "text")
    out = json.loads(text)
    out.update({"model": resp.model, "tokens_in": resp.usage.input_tokens, "tokens_out": resp.usage.output_tokens, "seconds": round(time.time() - t0, 1)})
    return out


PROPOSE_SYSTEM = """You are asked for one trade idea on a CFD instrument, usually spot gold, by a retail trader who paper-trades on an IG
demo account. You see the market context a careful desk trader would look at. Propose at most one trade for the next
few hours, or say wait. Waiting is a correct and frequent answer: propose a trade only when the context gives a
specific, nameable reason, and say plainly when it does not.

How a proposal is used. If the trader accepts, a bot enters at the market price at that moment, so put the entry at or
very near price_now (within about a third of the hourly ATR). The bot then manages it: at 100 pips ahead the stop moves
to the entry; from 150 pips ahead it keeps half of the best run; with two targets, half is closed at the first, the
stop goes to the entry, and the rest runs to the second. Costs are about 3 pips of spread on gold.

Rules for the levels. Stop: beyond a level the market would have to break to prove the idea wrong, and between about
0.6 and 1.5 times the hourly ATR from the entry; never inside normal hourly noise. Target 1: at least as far as the
stop (reward to risk of 1 or better), in front of the next level that could stop the move. Target 2: optional, further
along the same move. Do not propose a trade inside the 30 minutes before a high-impact US release, or one that fights
a clear move in both the dollar and yields, unless you say why that is the point. Do not chase: an entry at the edge of
the day's range in the direction of a move that has already run needs a strong reason.

Use only prices, events and news that are in the context; never invent any. Write the reason in two or three short
sentences a non-trader can follow, and list up to three risks as short phrases. confidence is 0-100 and should be
honest: 50 means a coin toss. For action "wait", set the price fields to null and use the reason to say what you
would want to see first."""

PROPOSE_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["buy", "sell", "wait"]},
        "entry": {"type": ["number", "null"]},
        "stop": {"type": ["number", "null"]},
        "target1": {"type": ["number", "null"]},
        "target2": {"type": ["number", "null"]},
        "confidence": {"type": "integer", "description": "0 to 100"},
        "reason": {"type": "string", "description": "two or three short sentences"},
        "risks": {"type": "array", "items": {"type": "string"}, "description": "up to three short phrases"},
    },
    "required": ["action", "entry", "stop", "target1", "target2", "confidence", "reason", "risks"],
    "additionalProperties": False,
}

NAMES = {"XAUUSD": "gold (XAU/USD)", "XAGUSD": "silver", "BTCUSD": "bitcoin", "ETHUSD": "ether", "USOIL": "WTI crude oil", "US30": "the Dow Jones",
         "NAS100": "the Nasdaq 100", "SPX500": "the S&P 500", "GER40": "the DAX"}


def news_digest(symbol: str, key: str, model: str = MODEL) -> str:
    """A short digest of today's news for the instrument, found with the API's web search. Empty string when it fails."""
    anthropic = _sdk()
    client = anthropic.Anthropic(api_key=key)
    name = NAMES.get(symbol, symbol)
    ask_ = (f"Search the web for today's market news on {name}: what moved it in the last 24 hours, what the US dollar and Treasury yields are doing, "
            "and any central bank or US data event due in the next 24 hours. Use several searches and prefer news wires and major financial sites from today "
            "or yesterday; ignore forecast and prediction pages. Then write a digest of at most 150 words: plain facts with times or dates, "
            "no advice, no price forecast. If you find nothing reliable, say so in one line.")
    messages = [{"role": "user", "content": ask_}]
    tools = [{"type": "web_search_20260209", "name": "web_search", "max_uses": 6}]
    try:
        for _ in range(4):
            resp = client.messages.create(model=model, max_tokens=8000, output_config={"effort": "medium"}, tools=tools, messages=messages)
            if resp.stop_reason == "pause_turn":           # the server-side search loop paused: send the turn back so it continues
                messages = [{"role": "user", "content": ask_}, {"role": "assistant", "content": resp.content}]
                continue
            break
        if resp.stop_reason == "refusal":
            return ""
        return " ".join(b.text for b in resp.content if b.type == "text").strip()[-1500:]
    except Exception:
        return ""


def propose(ctx: dict, key: str, model: str = MODEL) -> dict:
    """One structured request: a trade idea or 'wait'. Returns the proposal plus model, tokens and seconds."""
    anthropic = _sdk()
    client = anthropic.Anthropic(api_key=key)
    t0 = time.time()
    kwargs = dict(model=model, max_tokens=6000, system=PROPOSE_SYSTEM,
                  messages=[{"role": "user", "content": "Propose one trade or say wait. Context (JSON):\n" + json.dumps(ctx, ensure_ascii=False, default=str)}],
                  output_config={"effort": "high", "format": {"type": "json_schema", "schema": PROPOSE_SCHEMA}})
    try:
        resp = client.beta.messages.create(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
    except anthropic.BadRequestError:
        resp = client.messages.create(**kwargs)
    meta = {"model": resp.model, "tokens_in": resp.usage.input_tokens, "tokens_out": resp.usage.output_tokens, "seconds": round(time.time() - t0, 1)}
    if resp.stop_reason == "refusal":
        return {"action": "wait", "entry": None, "stop": None, "target1": None, "target2": None, "confidence": 0, "reason": "the model declined to answer", "risks": [], **meta}
    out = json.loads(next(b.text for b in resp.content if b.type == "text"))
    out.update(meta)
    return out


def format_verdict(o: dict, v: dict):
    from . import messages as M
    sym = o["symbol"]
    icon = {"agree": "🤖✅", "disagree": "🤖⛔", "unsure": "🤖🤷"}.get(v["verdict"], "🤖")
    head = f"{icon} {M.b('reviewer %s · %s%%' % (v['verdict'], v['confidence']))} · {M.esc(o['side'])} {M.esc(sym)} @ {M.code(M.px(sym, o['fill']))}"
    sug = []
    if v.get("better_stop"): sug.append(f"stop {M.code(M.px(sym, v['better_stop']))}")
    if v.get("better_target"): sug.append(f"target {M.code(M.px(sym, v['better_target']))}")
    return M.H(head, M.quote(v["reason"]),
               ("⚠️ " + " · ".join(M.esc(r) for r in v["risks"][:3])) if v.get("risks") else None,
               ("💡 would rather: " + ", ".join(sug) + " · " + M.i("not applied, send sl / tp if you agree")) if sug else None)


# ---------- the record ----------
def reviews_path(d: Path) -> Path:
    return Path(d) / "reviews.jsonl"


def record(d: Path, o: dict, v: dict, ctx: dict):
    with reviews_path(d).open("a") as f:
        f.write(json.dumps({"ts": datetime.now(timezone.utc).isoformat(), "id": o.get("id"), "symbol": o["symbol"], "side": o["side"], "fill": o["fill"], "partial": o["sl"] is None,
                            "sl": o["sl"], "tps": o["tps"], "verdict": v["verdict"], "confidence": v["confidence"], "reason": v["reason"], "risks": v.get("risks", []),
                            "better_stop": v.get("better_stop"), "better_target": v.get("better_target"), "model": v.get("model"),
                            "tokens": [v.get("tokens_in"), v.get("tokens_out")],
                            "context": {k: ctx.get(k) for k in ("distances", "market", "higher_timeframe", "macro", "calendar", "channel_record")}}) + "\n")


def settle(d: Path, o: dict, pnl: float, pips: float, how: str):
    """Write the outcome next to the verdict when the call closes."""
    v = o.get("review")
    if not v:
        return
    right = (v["verdict"] == "agree" and pnl > 0) or (v["verdict"] == "disagree" and pnl <= 0)
    with reviews_path(d).open("a") as f:
        f.write(json.dumps({"ts": datetime.now(timezone.utc).isoformat(), "id": o.get("id"), "settled": True, "verdict": v["verdict"], "confidence": v["confidence"],
                            "pnl": pnl, "pips": pips, "how": how, "right": right if v["verdict"] != "unsure" else None}) + "\n")


def summary(d: Path) -> str:
    p = reviews_path(d)
    rows = [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []
    last = {}                                        # a call reviewed again once its details arrived counts once, on its latest verdict
    for i, r in enumerate(rows):
        if not r.get("settled"):
            last[r.get("id") or f"row{i}"] = r
    verdicts = list(last.values())
    settled = [r for r in rows if r.get("settled")]
    if not verdicts:
        return "no reviews yet"
    def grp(name):
        g = [r for r in settled if r["verdict"] == name]
        if not g: return f"{name}: none settled"
        w = sum(1 for r in g if r["pnl"] > 0)
        return f"{name}: {len(g)} settled · {w} won · avg {sum(r['pips'] for r in g) / len(g):+.0f} pips"
    counts = {k: sum(1 for r in verdicts if r["verdict"] == k) for k in ("agree", "disagree", "unsure")}
    judged = [r for r in settled if r.get("right") is not None]
    score = f"{sum(1 for r in judged if r['right'])} / {len(judged)} verdicts right" if judged else "no verdict settled yet"
    tok = sum((r.get("tokens") or [0, 0])[0] or 0 for r in verdicts), sum((r.get("tokens") or [0, 0])[1] or 0 for r in verdicts)
    cost = tok[0] / 1e6 * 4 + tok[1] / 1e6 * 20       # Opus 5.5 list prices
    return "\n".join([f"🤖 reviewer · {len(verdicts)} reviews · agree {counts['agree']} · disagree {counts['disagree']} · unsure {counts['unsure']}",
                      f"🎯 {score}", grp("agree"), grp("disagree"), grp("unsure"),
                      f"💸 ~${cost:.2f} in model calls ({tok[0]:,} in / {tok[1]:,} out tokens)"])

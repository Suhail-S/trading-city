"""How the bot's Telegram messages look.

The bot posts from a user account through Telethon, so it can use Telegram's standard entities: bold, italic, inline
code, code blocks, links and quotes (plain or collapsible). Headings and tables from the 2026 rich-text editor are not
available on this path. The house style:

    line 1    one status icon, then the bold subject: what happened, to which call
    numbers   every price a person may want to copy is inline code (tap to copy in every Telegram app)
    detail    one fact per line, label first; nothing that is not needed to act
    source    the channel's own words in a quote block; long reasoning in a quote too
    footers   broker and bookkeeping lines in italic, last

Every builder returns Html. Anything dynamic goes through esc(). plain() gives the same message without markup, for
logs and tests; to_html() makes any string safe to send with parse_mode="html".
"""
from __future__ import annotations

import html as _html
import re

from .instruments import info, pips as to_pips


class Html(str):
    """A message already written as Telegram HTML."""


def esc(s) -> str:
    return _html.escape(str(s), quote=False)


def H(*lines) -> Html:
    return Html("\n".join(str(l) for l in lines if l not in (None, "")))


def b(s) -> str: return f"<b>{esc(s)}</b>"
def i(s) -> str: return f"<i>{esc(s)}</i>"
def code(s) -> str: return f"<code>{esc(s)}</code>"
def pre(s) -> str: return f"<pre>{esc(s)}</pre>"
def quote(s, expandable: bool = False) -> str: return f"<blockquote{' expandable' if expandable else ''}>{esc(s)}</blockquote>"


_TAG = re.compile(r"</?(?:b|i|u|s|code|pre|blockquote|a)(?:\s[^>]*)?>")


def plain(m) -> str:
    """The message without markup."""
    return _html.unescape(_TAG.sub("", m)) if isinstance(m, Html) else str(m)


def to_html(m) -> str:
    """Safe to send with parse_mode='html': Html as is, anything else escaped."""
    return str(m) if isinstance(m, Html) else esc(m)


def px(symbol: str, v) -> str:
    """A price the way the market quotes it: gold 4128.43, EUR/USD 1.08512, no trailing zeros."""
    if v is None:
        return "—"
    pip = info(symbol)["pip"]; dp = 0
    while pip < 1 and dp < 6:
        pip *= 10; dp += 1
    return f"{v:.{dp + 1}f}".rstrip("0").rstrip(".")


def who(o: dict) -> str:
    return f"{o['side']} {o['symbol']}"


def tag(o: dict) -> str:
    """'#14': the short name of a call. It heads every message about the call and works in commands (close #14)."""
    return "#" + str(o.get("id", "")).rsplit(":", 1)[-1] if o.get("id") else ""


def title(o: dict) -> str:
    """Bold side and market, then the call's tag as tap-to-copy code."""
    return b(who(o)) + (f" {code(tag(o))}" if tag(o) else "")


def dot(o: dict) -> str:
    return "🟢" if o["side"] == "BUY" else "🔴"


def _pips(symbol: str, a: float, b_: float) -> str:
    return f"{abs(to_pips(symbol, a - b_)):.0f} pips"


def levels(o: dict, ref: float | None = None) -> list[str]:
    """The stop and target lines of a call."""
    sym = o["symbol"]; ref = ref if ref is not None else o["fill"]
    stop = f"Stop {code(px(sym, o['sl']))} · {_pips(sym, o['sl'], ref)}" if o.get("sl") is not None else "Stop — not posted yet"
    if o.get("tps"):
        tgt = "Target " + " → ".join(code(px(sym, t)) for t in o["tps"]) + f" · {_pips(sym, o['tps'][0], ref)}"
    else:
        tgt = "Target — not posted yet"
    return [stop, tgt]


# ---------- trade events ----------
def entry(o: dict, text: str, market: bool, is_test: bool, mirror: str | None = None, past: tuple | None = None) -> Html:
    sym = o["symbol"]
    head = f"{'🧪' if is_test else dot(o)} {title(o)} · {o['units']:g} {info(sym)['unit']}" + (" · TEST" if is_test else "")
    where = "at market" if market else f"posted {px(sym, o['posted'])}"
    return H(head, f"Entry {code(px(sym, o['fill']))} · {where}", *levels(o),
             i(f"Taken at once, {past[0]:.0f} pips past the posted level: from here {past[1]:.0f} pips to the target, {past[2]:.0f} to the stop") if past else None,
             i("Double size for two targets: half closes at the first, half runs to the second") if o.get("doubled") else None,
             quote(text[:160]) if text else None, mirror)


def pending(r: dict, price: float | None, changed: list[str] | None = None) -> Html:
    """A call that waits for its level: the channel posted a zone or a pending order away from the price."""
    sym = r["symbol"]; zone = f"{px(sym, r['posted'])}–{px(sym, r['far'])}" if r.get("far") is not None else px(sym, r["posted"])
    head = f"⏳ {title(r)} · waiting for {code(px(sym, r['posted']))}" + (f" · {esc(' · '.join(changed))}" if changed else "")
    gap = f" · {_pips(sym, r['posted'], price)} away" if price is not None else ""
    return H(head, f"Zone {esc(zone)} · now {code(px(sym, price))}{gap}" if price is not None else f"Zone {esc(zone)}", *levels(r, r["posted"]),
             i("Opens at the market when the price gets there · dropped if the stop or the target is reached first, or after 12 h · cancel " + tag(r) + " to drop it"),
             quote(r.get("text", "")[:160]) if not changed and r.get("text") else None)


def pending_block(r: dict, price: float | None) -> list[str]:
    sym = r["symbol"]
    return [f"⏳ {title(r)} · waiting for {code(px(sym, r['posted']))}" + (f" · now {px(sym, price)} · {_pips(sym, r['posted'], price)} away" if price is not None else ""), *levels(r, r["posted"])]


def pending_dropped(r: dict, why: str) -> Html:
    return H(f"🗑 {title(r)} · not taken", esc(why[0].upper() + why[1:]))


def condition_set(o: dict, c: dict, price: float | None) -> Html:
    sym = o["symbol"]; at = c["at"][11:16]
    return H(f"⏱ {title(o)} · exit condition from the channel",
             f"Out if the {c['tf']}-minute candle closes {esc(c['dir'])} {code(px(sym, c['level']))} · checked at {at} UTC" + (f" · now {px(sym, price)}" if price is not None else ""),
             quote(c.get("text", "")[:160]))


def condition_result(o: dict, c: dict, price: float) -> Html:
    return H(f"⏱ {title(o)} · condition not met", f"{px(o['symbol'], price)} is not {esc(c['dir'])} {px(o['symbol'], c['level'])} · staying in")


def condition_noted(text: str) -> Html:
    return H(f"💬 {b('Channel set a condition')} · nothing done", i("It depends on something later (\"if ...\"); read it and act by hand if you want"), quote(text[:160]))


def mirror_ok(contracts: float, units: float, unit: str, deal) -> str:
    return f"<i>IG demo · {contracts:g} contracts = {units:g} {esc(unit)} · deal</i> {code(deal)}"


def mirror_failed(error: str, not_counted: bool = False) -> str:
    return f"⚠️ {esc(error)}" + (f"\n{i('Not counted: IG did not take this call, so it is followed here but never scored in the ledger')}" if not_counted else "")


def restated(o: dict, changed: list[str], text: str) -> Html:
    level = next((c for c in changed if c.startswith("level ")), None)       # a market entry that now has its posted level
    return H(f"🔁 {title(o)} · same call again" + (", details added" if changed else ", nothing new"),
             f"Posted {esc(level)}" if level else None, *(levels(o) if changed else []),
             next((i(c[0].upper() + c[1:]) for c in changed if c.startswith("size ")), None), quote(text[:160]))


def ignored(what: str, reason: str, text: str) -> Html:
    return H(f"🚫 {b('Ignored')} · {esc(what)}", esc(reason), quote(text[:160]) if text else None)


def stop_corrected(side: str, symbol: str, entry_: float, said: float, used: float) -> Html:
    return H(f"✏️ {b('Stop corrected')} · {esc(side)} {esc(symbol)}",
             f"The call says stop {px(symbol, said)}, on the profit side of a {esc(side)} at {px(symbol, entry_)} · taking it as {code(px(symbol, used))}")


def stop_moved(o: dict, old, new: float, by: str = "channel") -> Html:
    sym = o["symbol"]
    return H(f"✏️ {b('Stop moved')} · {title(o)}", f"{code(px(sym, old))} → {code(px(sym, new))} · {esc(by)}")


def secure_later(o: dict, pips: int, best: float, text: str) -> Html:
    return H(f"⏱ {title(o)} · stop to entry once {b(f'+{pips} pips')}", f"Best so far {best:+.0f} pips · the stop stays at {code(px(o['symbol'], o['sl']))} until then", quote(text[:160]))


def close_kept(o: dict, theirs: float, text: str) -> Html:
    sym = o["symbol"]
    return H(f"🙅 {title(o)} · kept open", f"The channel closed its entry at {code(px(sym, theirs))}; ours is at {code(px(sym, o['posted']))}, a different one", quote(text[:160]))


def stop_kept(o: dict, said: float, ours: float, why: str) -> Html:
    sym = o["symbol"]
    return H(f"ℹ️ {b('Stop kept')} · {title(o)}", f"Channel says {px(sym, said)} · {esc(why)} {code(px(sym, ours))}, kept")


def stop_locked(o: dict, old, new: float, why: str) -> Html:
    sym = o["symbol"]
    return H(f"🔒 {b('Stop locked')} · {title(o)}", f"{code(px(sym, old))} → {code(px(sym, new))}", i(why))


def target_set(o: dict, new: float, old, by: str = "") -> Html:
    sym = o["symbol"]
    return H(f"🏁 {b('Target')} " + " → ".join(code(px(sym, x)) for x in o["tps"]) + f" · {title(o)}" + (f" · was {px(sym, old)}" if old is not None else ""),
             i(by[0].upper() + by[1:]) if by else None)


def half_out(o: dict, pct: int, price: float, how: str, pnl: float, pips: float, part: float, rest: float, nxt, ig_note: str = "") -> Html:
    sym = o["symbol"]; unit = info(sym)["unit"]
    return H(f"🏁 {b(f'{pct}% out')} · {title(o)} · {esc(how)}",
             f"{b(f'{pnl:+.2f}')} · {pips:+.0f} pips on {part:g} {unit} · exit {code(px(sym, price))}",
             f"Rest: {rest:g} {unit} runs to " + (code(px(sym, nxt)) if nxt is not None else "the stop"),
             i(ig_note) if ig_note else None)


def closed(o: dict, price: float, how: str, pnl: float, pips: float, total: float, wins: int, losses: int) -> Html:
    sym = o["symbol"]
    return H(f"{'✅' if pnl > 0 else '❌'} {b('Closed')} {title(o)} · {esc(how)}",
             f"{b(f'{pnl:+.2f}')} · {pips:+.0f} pips · exit {code(px(sym, price))}",
             i("Not counted: IG never took this call") if o.get("not_counted") else None,
             f"Total {b(f'{total:+.2f}')} · {wins} W / {losses} L")


def test_closed(o: dict, price: float, how: str, pnl: float) -> Html:
    return H(f"🧪 {b('Test closed')} · {title(o)} · {esc(how)}", f"{pnl:+.2f} · exit {code(px(o['symbol'], price))} · not counted")


# ---------- the watcher and status ----------
def position_block(o: dict, price: float | None, mins: int | None = None, money: float | None = None, on_ig: bool = False) -> list[str]:
    sym = o["symbol"]; buy = o["side"] == "BUY"
    if price is None:
        return [f"{dot(o)} {title(o)} · in {code(px(sym, o['fill']))} · no price", *levels(o)]
    move = (price - o["fill"]) if buy else (o["fill"] - price)
    best = (o["high"] - o["fill"]) if buy else (o["fill"] - o["low"])
    head = f"{dot(o)} {title(o)} · {o['units']:g} {info(sym)['unit']}" + (" · ½ out" if o.get("half_done") else "") + (f" · {mins} min" if mins is not None else "") + (" · not counted (not on IG)" if o.get("not_counted") else "")
    result = f"{b(f'{to_pips(sym, move):+.0f} pips')}" + (f" · ${money:+,.2f}" + (" on IG" if on_ig else "") if money is not None else "") + f" · best {to_pips(sym, best):+.0f}"
    return [head, result, f"Now {code(px(sym, price))} · in {px(sym, o['fill'])}", *levels(o, price)]


def watcher(block: list[str], n: int = 1, of: int = 1, footer: str | None = None) -> Html:
    """One open call. With several open, each gets its own message (reply or react to it to act on that call)."""
    return H(f"👁 {block[0]}" + (f" · {n} of {of}" if of > 1 else ""), *block[1:], i(footer) if footer else None)


def status(gold, blocks: list[list[str]], st: dict, sizes: str, mirror: bool, review: bool) -> Html:
    lines = [f"📊 {b('Status')} · gold {code(f'{gold:.2f}') if gold else 'no price'}"]
    if blocks:
        for blk in blocks:
            lines += ["", *blk]
        lines.append("")
    else:
        lines.append("No open call")
    lines.append(f"Ledger {b('%+.2f' % st['pnl'])} · {st['wins']} W / {st['losses']} L · {st['calls']} calls since {esc(st['started'])}")
    sec = st.get("secure"); rules = [esc(sizes), f"mirror {'on' if mirror else 'off'}", f"secure {sec['be']}/{sec['lock']}" if sec else "secure off",
                                     f"split {st.get('split')}%" if st.get("split") else "split off",
                                     "double on" if st.get("double", True) and st.get("split") else "double off", f"review {'on' if review else 'off'}", f"wait {'on' if st.get('wait') else 'off'}"]
    lines.append(i(("PAUSED · " if st.get("paused") else "") + " · ".join(rules)))
    return Html("\n".join(lines))


def ledger_table(rows: list[dict]) -> Html:
    out = ["when         side  in → out              P&L  how"]
    for r in rows:
        sym = r.get("symbol", "XAUUSD")
        io = f"{px(sym, r['fill'])}→{px(sym, r['exit'])}"
        out.append(f"{r['closed'][5:16].replace('T', ' ')}  {r['side']:<4}  {io:<17} {r['pnl']:>8.2f}  {r['how'][:22]}" + ("" if sym == "XAUUSD" else f"  {sym}") + ("  †" if r.get("ig_corrected") else "") + ("  ✗" if r.get("not_counted") else ""))
    notes = [n for n, ok in (("† corrected to IG's actual result", any(r.get("ig_corrected") for r in rows)), ("✗ not counted: IG did not take it", any(r.get("not_counted") for r in rows))) if ok]
    return H(f"📒 {b('Last closed calls')}", pre("\n".join(out)), i(" · ".join(notes)) if notes else None)


def reconcile(days: int, ig_total: float, book_total: float, pairs: list, ig_only: list, book_only: list, ig_line: str = "") -> Html:
    """IG's deals against the ledger. Only trades that differ by more than $10 are listed; the rest is spread and slippage."""
    gap = ig_total - book_total
    lines = [f"🧾 {b('IG vs ledger')} · last {days} days", f"IG {b(f'{ig_total:+,.2f}')} · ledger {b(f'{book_total:+,.2f}')} · gap {code(f'{gap:+,.2f}')}"]
    big = []
    for deals, rows in pairs:
        ig = sum(d["pnl"] for d in deals); bk = sum(r["pnl"] for r in rows); diff = ig - bk
        if abs(diff) > 10:
            r = rows[0]; sym = r.get("symbol", "XAUUSD")
            big.append(f"{esc(tag(r) or r['opened'][5:16])} {esc(r['side'])} · IG {ig:+,.2f} ({px(sym, deals[0]['in'])}→{px(sym, deals[-1]['out'])}) · book {bk:+,.2f} ({px(sym, r['fill'])}→{px(sym, rows[-1]['exit'])}) · {b(f'{diff:+,.2f}')}" + (" · ledger already corrected to IG" if r.get("ig_corrected") else ""))
    small = len(pairs) - len(big)
    if big:
        lines += ["", b("Trades that differ by more than $10"), *big]
    if small:
        lines.append(i(f"{small} other matched trade(s) differ only by spread and slippage"))
    if ig_only:
        lines += ["", b("On IG, not in the ledger"), *[f"{esc(d['open'][5:16].replace('T', ' '))} {'SELL' if d['size'] < 0 else 'BUY'} {px('XAUUSD', d['in'])}→{px('XAUUSD', d['out'])} · {d['pnl']:+,.2f}" for d in ig_only]]
    if book_only:
        lines += ["", b("In the ledger, not on IG"), *[f"{esc(tag(r) or r['opened'][5:16])} {esc(r['side'])} {px(r.get('symbol', 'XAUUSD'), r['fill'])}→{px(r.get('symbol', 'XAUUSD'), r['exit'])} · {r['pnl']:+,.2f} · {esc(r['how'][:30])}" + (" · not counted" if r.get("not_counted") else "") for r in book_only]]
    if ig_line:
        lines += ["", i(ig_line.strip())]
    return Html("\n".join(lines))


def balance(cash: float, pl: float, available: float, margin: float, positions: list) -> Html:
    pos = [f"{'🟢' if d == 'BUY' else '🔴'} {esc(d)} {esc(sz)} @ {code(lv)} {esc(nm)}" for d, sz, lv, nm in positions] or ["No open positions"]
    return H(f"🏦 {b('IG demo')} · equity {b(f'${cash + pl:,.2f}')}", f"Cash ${cash:,.2f} · available ${available:,.2f}",
             f"Running P&L ${pl:+,.2f} · margin in use ${margin:,.2f}", *pos)


HELP = [
    ("Now", [("status", "open calls, prices, totals"), ("ledger", "last 10 closed calls"), ("bal", "IG demo balance and positions"),
             ("reviews", "how the reviewer's verdicts have scored"), ("last", "last 5 channel messages and how they were read"),
             ("reconcile", "IG's deals against the ledger, trade by trade (IG rations this: once a day is plenty)")]),
    ("Trade", [("close", "close the latest open call"), ("close XAUUSD", "close every call on that market"), ("close all", "close everything"),
               ("sl 3993", "move the stop of the open call"), ("tp 4020", "set the target of the open call"), ("be", "stop to the entry"),
               ("close #14", "any of these on one call: add its tag, or reply to one of its messages"),
               ("cancel", "drop a call that is still waiting for its price (cancel #14 · cancel all)"),
               ("copy", "the last call as text, ready to fix and send back"), ("call XAUUSD SELL NOW 4017 SL 4021", "take that text as a real call now"),
               ("review", "ask Claude about the open call now"), ("signal", "ask Claude for a call of its own; reply go or react 👍 to take it"),
               ("test", "a fake gold call that closes in seconds, not counted")]),
    ("Rules", [("size 10", "gold size in oz from the next call"), ("size BTCUSD 0.5", "size for another market"),
               ("secure 100 150", "stop to entry at +100 pips, keep half the run from +150"), ("secure off", "only the channel moves stops"),
               ("split 50", "half out at the first target, the rest runs to the second"), ("split off", "all out at the first target"),
               ("double on", "a two-target call trades twice the size, so each half is a normal position"), ("double off", "always the usual size"),
               ("wait off", "a call posted away from the price is taken at once while the target is further than the stop"), ("wait on", "always wait for the price to reach the posted level"),
               ("mirror on", "also place calls on the IG demo"), ("mirror off", "paper only"),
               ("pause", "take no new calls"), ("resume", "take calls again")]),
    ("Extras", [("watch 5m", "an update every 5 minutes while a call is open"), ("watch off", "no updates"),
                ("review on", "a second opinion on every call"), ("review off", "silence the reviewer"),
                ("clear", "delete my messages here"), ("help", "this list")]),
]


REACTIONS = {"👎": "close", "👌": "be", "🤔": "review", "👀": "status"}


def help_text() -> Html:
    lines = [f"📋 {b('Commands')} · tap one to copy it"]
    for name, cmds in HELP:
        lines.append("")
        lines.append(b(name))
        lines += [f"{code(c)}  {esc(d)}" for c, d in cmds]
    lines += ["", b("Zones and pending orders"), "A call posted away from the price (a zone like 3575–3583, or \"pending\") waits for the price to reach its near edge, then opens at the market. Status lists what is waiting.",
              "", b("On one call"), "Reply to any message about a call with a command and it applies to that call.",
              "Or react to the message: 👎 close · 👌 stop to entry · 🤔 ask the reviewer · 👀 where it stands"]
    return Html("\n".join(lines))


def call_text(symbol: str, side: str, entry, stop, tps: list) -> str:
    """A call written the way the channel writes one: XAUUSD SELL NOW 4100 / SL 4110 / TP 4088 / TP 4078."""
    return "\n".join([f"{symbol} {side} NOW {px(symbol, entry)}", f"SL {px(symbol, stop)}"] + [f"TP {px(symbol, x)}" for x in tps])


def proposal(p: dict, price: float | None, valid_min: int, warn: str = "") -> Html:
    """Claude's own trade idea, waiting for a go."""
    sym = p["symbol"]
    if p["action"] == "wait":
        return H(f"🤖 {b('Claude signal')} · {esc(sym)} · {b('wait')} · {p['confidence']}%", quote(p["reason"]),
                 ("⚠️ " + " · ".join(esc(r) for r in p["risks"][:3])) if p.get("risks") else None, i("No trade proposed. Send signal again later."))
    o = {"symbol": sym, "side": p["side"], "fill": p["entry"], "sl": p["stop"], "tps": p["tps"]}
    risk = abs(p["entry"] - p["stop"]); rr = abs(p["tps"][0] - p["entry"]) / risk if risk and p["tps"] else None
    return H(f"🤖 {b('Claude signal')} · {dot(o)} {b(who(o))} · {p['confidence']}%",
             f"Entry {code(px(sym, p['entry']))}" + (f" · now {px(sym, price)}" if price else ""),
             *levels(o), (f"Reward to risk {rr:.1f} : 1" if rr else None),
             quote(p["reason"]), ("⚠️ " + " · ".join(esc(r) for r in p["risks"][:3])) if p.get("risks") else None,
             ("❗ " + esc(warn)) if warn else None,
             pre(call_text(sym, p["side"], p["entry"], p["stop"], p["tps"])),
             i(f"Reply go or react 👍 to take it · reply no or react 👎 to drop it · valid {valid_min} min"))


def started(channel: str, feed: str, open_calls: list[str]) -> Html:
    return H(f"📡 {b('Signal follower is live')}", f"Listening to {esc(channel)} · prices from {esc(feed)}",
             ("Open: " + " · ".join(esc(c) for c in open_calls)) if open_calls else "No open call",
             i("Every call, stop move and close is posted here. Send help for the commands."))

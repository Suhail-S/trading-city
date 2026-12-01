"""Parse a Telegram signal channel's calls (the "UNICO FX" style) into structured signals.

Handled messages (English or Arabic, case-insensitive, punctuation-tolerant):
    XAUUSD SELL NOW 4118 / Sl 4125 (70pip) / TP 4107 / Tp 4095       -> a new gold call
    BTCUSD BUY NOW 80590 Sl 80240                                      -> a new bitcoin call (any instrument in instruments.py)
    XAUUSD BUY NOW 4139/40  SL 4148  TP 4125                          -> entry zone, first number used
    اشتري ذهب الان  |  Sl 4026  |  AT 4035 TP 4044 TP4050             -> one call in three messages: market entry, then
                                                                        its stop, then its level and targets
    خرجنا | TP1 DONE | close now                                      -> close
    نزلي ستوبك علي 4126  |  move sl to 4126  |  SL 4126               -> stop update on the open call
    اشتري ظهب الان 60                                                 -> the same with gold misspelled (ظهب, دهب) and a short level
    بيع من 3575-3583 ستوب 3588 هدف 3610-3580                           -> a zone: the book waits for the price to reach 3575 (a pending
                                                                        order) unless it is already there; targets 3610 then 3580
    بيع معلق من 3561-3565 ستوب 3570 هدف 3547 | امر معلق بيع من 3666    -> pending orders, same thing
    بيع 3882 هدف اول 3879 هدف ثاني 3876 ... ايقاف خساره 3896            -> numbered targets and "stop loss" in Arabic
    عند 3740 اغلق نصف العقد                                             -> half out when the price reaches 3740
    اذا اغلقت فوق 3530.5 نخرج (النصف ساعه)                              -> a condition: exit if the half-hour candle closes above it
    الصفقات ملغيه                                                        -> a pending order is cancelled
    الي خرج يدخل الان 17 ب ستوب 21                                    -> entry with no side word, levels in shorthand (the
                                                                        book reads 17/21 as 4017/4021 next to the live price)
    نامن الصفقات علي 4017 | امن دخولك علي 4059 | secure at 4017         -> stop to that level
    امن دخولك علي 3900 / هدفك 3930                                       -> stop AND target in one message
    تامين علي الدخول | تامين بعد 150نقطه ربح | secured                   -> stop to the entry (no level given)
    TP DONE ... | close now | اغلق  |  TP 1 done                      -> close / take profit notice
A call that names no instrument is a gold call. One that leads with an instrument we do not know
(LTCUSD ...) is tagged "?LTCUSD" and the book refuses it instead of guessing.
Anything else (hearts, "RR4.8", congratulations) is ignored.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .instruments import detect, unknown

PIPS = r"(?:\(?\s*\d+\s*(?:pips?|نقط\w*|points?|pts)\s*\)?)"   # a pip count such as "(70pip)", "20pip", "60نقطه": never a level
NUM = r"(\d{2,}(?:[.,]\d+)?|\d[.,]\d+)(?!\d)(?!\s*(?:pips?|نقط|points?|pts))"   # 4118 · 4123,5 · 80590 · 1.0850 — never "1" (TP 1 done), "20pip" nor the "20" of "200 نقطه"
BUY_WORDS = ("BUY", "LONG", "شراء", "نشتري", "اشتري", "اشترى", "اشتر")
SIDE = r"(?<!\w)(BUY|LONG|SELL|SHORT|شراء|نشتري|اشتري|اشترى|اشتر|بيع|نبيع)(?!\w)(?:\s*(?:(?:ال)?[ذظد]هب|gold|xau\s*usd))?(?:\s*(?:معلق|pending|limit))?"   # "اشتري ذهب الان", "بيع معلق من 3561": the market or "pending" may sit between the verb and the level
ENTRY = re.compile(SIDE + r"\s*(NOW|الان|الآن)?\s*(من|عند|@|at)?\s*" + NUM + r"(?:\s*[/\-–]\s*(\d{1,5}(?:[.,]\d+)?)(?!\d))?", re.I)   # "4056/57", "3575-3583": a zone, both edges kept
# "اشتري ذهب الان" / "buy now" with no price at all: a call at the market price (the level, stop and targets follow in later messages)
MARKET = re.compile(SIDE + r"\s*(?:NOW|الان|الآن)(?![^\n]*\d)", re.I)
# "يدخل الان 17 ب ستوب 21" / "enter now 4017": an entry with no side word; the book takes the side from where the stop sits
ENTER = re.compile(r"(?:يدخل\w*|ادخل\w*|أدخل\w*|دخول|ندخل|enter|entry|re-?enter|^\W*AT|^\W*@)\s*(?:الان|الآن|now|again)?\s*(?:من|عند|ب|@|at)?\s*" + NUM, re.I | re.M)
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")
SL = re.compile(r"(?:\bSL|\bS\.L|\bSTOP(?:\s*LOSS)?|ا?ستوب(?:ك|كم|نا|ات)?|ايقاف(?:\s*ال?خسار\w*)?|وقف\s*ال?خسار\w*)\s*" + PIPS + r"?[^\d\n]{0,14}?" + NUM, re.I)
# "نامن الصفقات علي 4017" / "تامين علي الدخول" / "secure at 4017" / "lock it": stop to that level, or to the entry when no level is given
SECURE = re.compile(r"(?<!\w)(?:نامن|نأمن|نؤمن|تامين|تأمين|امن\w*|أمن\w*|زيرو|secure|lock)\s*(?:الصفقات|الصفقه|الصفقة|العقد|العقود|لعقد|دخولك|دخولكم|الدخول|دخول|your\s+entry|the\s+trade|it)?\s*(?:(?:علي|على|عند|at|@|to)\s*" + NUM + r")?", re.I)
# "بعد تحقيق 50 نقطه امن دخولك" / "secure after 150 pips": a secure that applies once the call is that many pips ahead, not now
AFTER_PIPS = re.compile(r"(?:بعد|اذا|إذا|لو|after|once|when|if)\s*(?:تحقيق|تحقق|حقق\w*|الوصول|وصول|وصل\w*|reaching|hitting|making|you\s+(?:hit|reach|make))?\s*(?:ل|الى|إلى|to)?\s*\+?\s*(\d{1,4})\s*(?:pips?|نقط\w*|points?|pts)", re.I)
TO_ENTRY = re.compile(r"(?:الدخول|نقطة الدخول|نقطه الدخول|الانتري|entry|break\s*even|\bBE\b)", re.I)
ORD = r"(?:\s*(?:ال)?(?:اول|أول|ثاني|تاني|ثالث|تالت|رابع|خامس|سادس|سابع|ثامن|تاسع|عاشر)|\s*[1-3]\b)?"
TPWORD = r"(?:\bTP|هدف(?:ك|كم|نا|ي|ين|ها)?|تارجت|target)" + ORD + r"\s*[:=@]?\s*(?:علي|على|عند|at|@)?\s*"
TP = re.compile(TPWORD + NUM, re.I)
# "Tp 4067 / 4040" or "Tp 4067" with a bare "4040" on the next line: more targets listed after the first without a label
MORE_TP = re.compile(TPWORD + NUM + r"(?!\d)((?:(?:\s*[/,،&\-–]\s*|\s+)(?:و\s*)?(?:\d{2,}(?:[.,]\d+)?|\d[.,]\d+)(?![\d.,]*\d)(?!\s*(?:pips?|نقط|points?|pts)))+)", re.I)


def targets(flat: str) -> list:
    """Every target in a call: each number after a TP label, plus bare numbers that directly follow one."""
    out = [_f(x) for x in TP.findall(flat)]
    for m in MORE_TP.finditer(flat):
        first = _f(m.group(1))
        extra = [_f(x) for x in re.findall(r"\d{2,}(?:[.,]\d+)?|\d[.,]\d+", m.group(2))]
        at = out.index(first) + 1 if first in out else len(out)
        out[at:at] = [x for x in extra if x not in out]
    return out
MOVE_SL = re.compile(r"(نزل\w*\s+ستوب\w*|move\s+(?:your\s+)?(?:sl|stop)|sl\s+to|ستوب\w*\s+(?:علي|على|ع\b))\s*\D{0,12}" + NUM, re.I)
CLOSE = re.compile(r"\b(TP\s*\d?\s*DONE|FULL\s*TARGET|CLOSE\s+NOW|CLOSED|اغلق|اقفل|يغلق|نغلق|خروج|خرجنا|خرجت|طلعنا|نخرج|exit|exited|we\s+are\s+out|BREAK\s*EVEN)\b", re.I)
CLOSE_WHICH = re.compile(r"(?:اغلق|اقفل|يغلق|نغلق|close)\s*(?:عقد|العقد|صفقة|صفقه|الصفقه|the)?\s*(?:ال)?" + NUM, re.I)   # "اغلق 80": the entry at 3680
CLOSE_AT = re.compile(r"عند\s*" + NUM + r"\s*(?:اغلق|نغلق|اقفل|نخرج|خروج|close|exit)", re.I)          # "عند 3740 اغلق": close when the price gets there
HALF = re.compile(r"(?<!\w)(?:نصف|نص|half)(?!\w)")
COND = re.compile(r"(?<!\w)(?:اذا|إذا|لو|if)(?!\w)", re.I)                                        # "if the half-hour closes above 3530.5 we exit"
COND_LEVEL = re.compile(r"(فوق|اعلى|أعلى|above|over|تحت|اسفل|أسفل|below|under)\s*(?:من\s*)?" + NUM, re.I)
TIMEFRAMES = [(r"نصف\s*(?:ال)?ساع", 30), (r"ربع\s*(?:ال)?ساع", 15), (r"(?:اربع|أربع|4)\s*ساعات", 240), (r"ساع[هة]|hour", 60), (r"خمس\s*(?:ال)?دقائق|5\s*m", 5),
              (r"15\s*m", 15), (r"30\s*m", 30), (r"يوم|daily", 1440), (r"دقيق[هة]|1\s*m", 1)]
CANCEL = re.compile(r"(?<!\w)(?:ملغي\w*|ملغا\w*|مغلي\w*|الغاء|إلغاء|الغي|cancel\w*)(?!\w)", re.I)
TP_DONE_N = re.compile(r"\bTP\s*([1-3])\s*DONE|الهدف\s*الاول\s*(?:تم|وصل)|first\s+target\s+(?:done|hit)", re.I)
SET_TP = re.compile(r"(حط|ضع|set|put|take)\s*(?:your\s+)?(?:TP|تارجت|الهدف)\s*(?:[1-3]\b)?\s*[:=@]?\s*" + NUM, re.I)
# "هدفك 3930" / "الهدف 3930" / "target 3930" / "TP 3930" in a follow-up: a target, verb or not
TARGET = TP
RUNNING = re.compile(r"RUNN?I?NG\s*(\d+)\s*pip", re.I)


@dataclass
class Signal:
    kind: str                      # "entry" | "move_sl" | "set_tp" | "close" | "noise"
    side: str | None = None        # BUY / SELL; None on an entry = not said, the book takes it from the stop
    entry: float | None = None
    sl: float | None = None
    tps: list = field(default_factory=list)
    text: str = ""
    msg_id: int | None = None
    ts: str | None = None
    symbol: str | None = None      # instrument named in the message (None = not named; "?XXX" = named but unknown)
    to_entry: bool = False         # move_sl with no level: the stop goes to the call's entry ("secure at entry")
    secure: bool = False           # a protective "secure/تامين" move: it may tighten a stop, never loosen one
    after_pips: int | None = None  # on a secure: only once the call is this many pips ahead ("بعد تحقيق 50 نقطه امن دخولك")
    tp_n: int | None = None        # on a close: which target the channel says is done: 1, 2, 3; 0 = "TP DONE" with no number (the next
                                   # one in line); None = an outright close ("FULL TARGET", "close now", "خرجنا")
    reply_to: int | None = None    # the channel message this one replies to, when it is a reply (ties updates to a call)
    far: float | None = None       # an entry zone's other edge ("3575-3583": entry 3575, far 3583)
    now: bool = False              # the call says NOW/الان: in at the market, never a pending order
    pending: bool = False          # the call says معلق/pending: wait for the price to come to the level
    level: float | None = None     # on a close: "عند 3740 اغلق": close when the price gets there, not now
    which: float | None = None     # on a close: "اغلق 80": only the call entered at (36)80, if we hold one
    half: bool = False             # on a close: "اغلق نصف العقد": half, not all
    cond: bool = False             # the message is conditional ("اذا ... نخرج"): nothing to do now
    cond_dir: str | None = None    # a conditional exit: "above"/"below" cond_level at the close of a cond_tf-minute candle
    cond_level: float | None = None
    cond_tf: int | None = None


def _f(s: str) -> float:
    return float(s.replace(",", "."))


def parse(text: str, msg_id: int | None = None, ts: str | None = None, reply_to: int | None = None) -> Signal:
    t = text.replace("‏", " ").replace("‎", " ").translate(ARABIC_DIGITS)
    flat = " ".join(t.split())
    symbol = detect(flat)
    if symbol is None:
        u = unknown(flat)
        symbol = f"?{u}" if u else None
    common = dict(text=flat, msg_id=msg_id, ts=ts, symbol=symbol, reply_to=reply_to)
    e = ENTRY.search(flat)
    cond = bool(COND.search(flat))
    if cond and not e and not ENTER.search(flat):
        # "اذا اغلقت فوق 3530.5 نخرج" / "اذا ضربت تامين انتظر": a condition, not an order. A candle-close exit is passed on as one.
        c = COND_LEVEL.search(flat); tf = next((m for rx, m in TIMEFRAMES if re.search(rx, flat, re.I)), None)
        exit_ = CLOSE.search(flat) and not re.search(r"\bTP\s*\d?\s*DONE\b", flat, re.I)
        if c and exit_:
            return Signal("close", cond=True, cond_dir="above" if c.group(1) in ("فوق", "اعلى", "أعلى", "above", "over") else "below",
                          cond_level=_f(c.group(2)), cond_tf=tf or 0, **common)
        ap = AFTER_PIPS.search(flat)
        if ap and SECURE.search(flat) and not SL.search(flat):   # "اذا حققت 50 نقطه امن": a secure with a trigger
            return Signal("move_sl", to_entry=True, secure=True, after_pips=int(ap.group(1)), **common)
        return Signal("noise", cond=True, **common)
    if not e and not ENTER.search(flat) and CANCEL.search(flat) and not SL.search(flat) and not CLOSE.search(flat):
        return Signal("cancel", **common)                   # "الصفقات ملغيه": a pending order is off
    if not e and not ENTER.search(flat) and not (MARKET.search(flat) and "?" not in flat and "؟" not in flat):
        # a follow-up: it may move the stop, set a target, or both ("امن دخولك علي 3900 / هدفك 3930")
        tps = [_f(x) for x in TARGET.findall(flat)]
        m = MOVE_SL.search(flat)
        if m:
            return Signal("move_sl", sl=_f(m.group(2)), tps=tps, **common)
        if tps and not SL.search(flat) and not SECURE.search(flat):
            return Signal("set_tp", tps=tps, **common)
    if e and (symbol or SL.search(flat) or e.group(2) or e.group(3) or TP.search(flat)):   # a call names the market, carries a stop or target, says "buy NOW 4000" or "sell FROM 80"
        side = "BUY" if e.group(1).upper() in BUY_WORDS else "SELL"
        entry = _f(e.group(4))
        sl_m = SL.search(flat)
        far = _f(e.group(5)) if e.group(5) else None
        return Signal("entry", side, entry, _f(sl_m.group(1)) if sl_m else None, targets(flat), far=far, now=bool(e.group(2)),
                      pending=bool(re.search(r"معلق|pending|limit", flat, re.I)), **common)
    e2 = ENTER.search(flat)
    if e2 and (SL.search(flat) or TP.findall(flat)):    # side-less entry: needs a stop or a target so the book can tell BUY from SELL
        sl_m = SL.search(flat)
        return Signal("entry", None, _f(e2.group(1)), _f(sl_m.group(1)) if sl_m else None, targets(flat), **common)
    mk = MARKET.search(flat)
    if mk and "?" not in flat and "؟" not in flat:       # "buy gold now": in at the market, details to follow
        return Signal("entry", "BUY" if mk.group(1).upper() in BUY_WORDS else "SELL", None, None, [], now=True, **common)
    at = CLOSE_AT.search(flat)
    if at:                                               # "عند 3740 اغلق نصف العقد": (half) out when the price gets there
        return Signal("close", level=_f(at.group(1)), half=bool(HALF.search(flat)), **common)
    tps = [_f(x) for x in TARGET.findall(flat)]
    sl_only = SL.search(flat)
    if sl_only:                                          # an explicit stop level beats everything below
        return Signal("move_sl", sl=_f(sl_only.group(1)), tps=tps, **common)
    if re.search(r"\bTP\s*\d?\s*DONE\b", flat, re.I):    # "TP DONE 120pip زيرو": a target is done; the book takes half and secures, or closes
        d = TP_DONE_N.search(flat)
        return Signal("close", tp_n=(int(d.group(1)) if d and d.group(1) else 0), **common)
    sec = SECURE.search(flat)
    if sec:                                              # "secure at 4059" -> stop there; "secured" with no level -> stop to the entry
        if sec.group(1):
            return Signal("move_sl", sl=_f(sec.group(1)), tps=tps, secure=True, **common)
        ap = AFTER_PIPS.search(flat)                     # "after 50 pips, secure": once the call is 50 pips ahead
        return Signal("move_sl", to_entry=True, tps=tps, secure=True, after_pips=int(ap.group(1)) if ap else None, **common)
    if CLOSE.search(flat):
        d = TP_DONE_N.search(flat)
        n = (int(d.group(1)) if d.group(1) else 1) if d else (0 if re.search(r"\bTP\s*DONE\b", flat, re.I) else None)
        w = CLOSE_WHICH.search(flat)
        return Signal("close", tp_n=n, half=bool(HALF.search(flat)) and n is None, which=_f(w.group(1)) if w else None, **common)
    return Signal("noise", **common)

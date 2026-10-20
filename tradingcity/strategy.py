"""Entry signals. Each strategy looks at the Tape and answers: fire? which side? how 'charged'?

'Charged' is the distance to the trigger line measured in ATRs, turned into a 0..1 meter so the
dashboard can show "EMA50 cross ▲ CALL · 3.80 ATR away · 7% charged" like the original city.
"""
from __future__ import annotations

from dataclasses import dataclass

from .indicators import Tape

CALL, PUT = "CALL", "PUT"


@dataclass(frozen=True)
class Signal:
    side: str | None  # CALL, PUT or None (no entry this bar)
    charge: float  # 0..1 how close we are to firing
    label: str  # human line for the scanner panel
    distance_atr: float | None = None
    line: float | None = None  # the level that was crossed (for structure stops)
    strength: int = 1          # how many triggers agreed on this bar (the any-trigger rule can have 1 to 3)


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _charge_from_distance(dist_atr: float, charge_range: float) -> float:
    # 0 ATR away -> fully charged, charge_range ATR away -> 0
    return _clamp(1.0 - max(dist_atr, 0.0) / charge_range)


def _cross_up(prev_price: float, price: float, prev_line: float, line: float, confirm: float = 0.0) -> bool:
    return prev_price <= prev_line and price > line + confirm


def _cross_down(prev_price: float, price: float, prev_line: float, line: float, confirm: float = 0.0) -> bool:
    return prev_price >= prev_line and price < line - confirm


def _filters_ok(tape: Tape, params: dict, side: str) -> tuple[bool, str]:
    """Optional entry filters shared by all strategies.
    trend_filter: CALLs need price above VWAP and a non-falling EMA50; PUTs the mirror image.
    min_rel_volume: the signal bar must carry at least this much volume vs the 20-bar average.
    min_slope_atr: EMA50 must have moved at least this many ATRs (in the trade's direction) over slope_bars."""
    c, v = tape.last.close, tape.vwap.value
    if params.get("trend_filter"):
        if side == CALL and c < v:
            return False, "below VWAP"
        if side == PUT and c > v:
            return False, "above VWAP"
    slope = tape.ema_slope_atr(int(params.get("slope_bars", 10)))
    need = float(params.get("min_slope_atr", 0.0))
    if params.get("trend_filter") or need > 0:
        if slope is None:
            return False, "no slope yet"
        if side == CALL and slope < need:
            return False, f"EMA50 slope {slope:+.2f} ATR"
        if side == PUT and -slope < need:
            return False, f"EMA50 slope {slope:+.2f} ATR"
    mrv = float(params.get("min_rel_volume", 0.0))
    if mrv > 0 and tape.rel_volume() < mrv:
        return False, f"volume {tape.rel_volume():.1f}x"
    if params.get("chop_filter"):
        lb = int(params.get("chop_lookback", 20))
        n = tape.vwap_crosses(lb)
        if n >= int(params.get("chop_max_crosses", 3)):
            return False, f"chop · {n} VWAP crosses"
        if abs(c - v) < float(params.get("chop_min_atr", 0.25)) * (tape.atr.value or 1e-9):
            return False, "chop · hugging VWAP"
    if params.get("consensus"):
        e = tape.ema_slow.value
        if not tape.or_ready:
            return False, "opening range not done"
        if side == CALL and not (c > v and c > e and c > tape.or_high):
            return False, "no bull consensus"
        if side == PUT and not (c < v and c < e and c < tape.or_low):
            return False, "no bear consensus"
    return True, ""


def _gate(sig: Signal, tape: Tape, params: dict) -> Signal:
    """Apply the shared filters to a firing signal; a blocked signal keeps its charge but does not fire."""
    if sig.side is None:
        return sig
    ok, why = _filters_ok(tape, params, sig.side)
    if ok:
        return sig
    return Signal(None, 0.9, sig.label.replace("FIRE", f"blocked · {why}"), sig.distance_atr, sig.line, sig.strength)


def ema50_cross(tape: Tape, params: dict) -> Signal:
    """Price closes back above the EMA50 after being below it -> CALL.
    With sides=["CALL","PUT"] a close back below also fires a PUT."""
    atr = tape.atr.value or 1e-9
    ema, pema = tape.ema_slow.value, tape.prev_ema_slow
    c, pc = tape.last.close, tape.prev.close
    rng = float(params.get("charge_range_atr", 4.0))
    sides = params.get("sides", [CALL])
    confirm = float(params.get("confirm_atr", 0.0)) * atr
    if CALL in sides and _cross_up(pc, c, pema, ema, confirm):
        return _gate(Signal(CALL, 1.0, "EMA50 cross ▲ CALL · FIRE", 0.0, ema), tape, params)
    if PUT in sides and _cross_down(pc, c, pema, ema, confirm):
        return _gate(Signal(PUT, 1.0, "EMA50 cross ▼ PUT · FIRE", 0.0, ema), tape, params)
    dist = (ema - c) / atr  # positive when price is below the line (call setup forming)
    if dist >= 0 or PUT not in sides:
        side, d = CALL, abs(dist) if dist >= 0 else rng  # above the line: nothing forming for calls
        return Signal(None, _charge_from_distance(d, rng), f"EMA50 cross ▲ CALL · {d:.2f} ATR away", d)
    d = abs(dist)
    return Signal(None, _charge_from_distance(d, rng), f"EMA50 cross ▼ PUT · {d:.2f} ATR away", d)


def vwap_reclaim(tape: Tape, params: dict) -> Signal:
    """The 'OG' rule: price reclaims VWAP from below -> CALL (or loses it from above -> PUT)."""
    atr = tape.atr.value or 1e-9
    v, pv = tape.vwap.value, tape.prev_vwap
    c, pc = tape.last.close, tape.prev.close
    rng = float(params.get("charge_range_atr", 3.0))
    sides = params.get("sides", [CALL])
    confirm = float(params.get("confirm_atr", 0.0)) * atr
    if CALL in sides and _cross_up(pc, c, pv, v, confirm):
        return _gate(Signal(CALL, 1.0, "VWAP reclaim ▲ CALL · FIRE", 0.0, v), tape, params)
    if PUT in sides and _cross_down(pc, c, pv, v, confirm):
        return _gate(Signal(PUT, 1.0, "VWAP lost ▼ PUT · FIRE", 0.0, v), tape, params)
    dist = (v - c) / atr
    if dist >= 0 or PUT not in sides:
        d = abs(dist) if dist >= 0 else rng
        return Signal(None, _charge_from_distance(d, rng), f"VWAP reclaim ▲ CALL · {d:.2f} ATR away", d)
    d = abs(dist)
    return Signal(None, _charge_from_distance(d, rng), f"VWAP lost ▼ PUT · {d:.2f} ATR away", d)


def trend(tape: Tape, params: dict) -> Signal:
    """TREND worker: EMA9 crosses EMA50, confirmed by price on the same side of VWAP. Both sides."""
    atr = tape.atr.value or 1e-9
    f, pf = tape.ema_fast.value, tape.prev_ema_fast
    s, ps = tape.ema_slow.value, tape.prev_ema_slow
    c = tape.last.close
    v = tape.vwap.value
    rng = float(params.get("charge_range_atr", 1.5))
    sides = params.get("sides", [CALL, PUT])
    if pf is None:
        return Signal(None, 0.0, "TREND · warming up")
    if CALL in sides and _cross_up(pf, f, ps, s) and c > v:
        return _gate(Signal(CALL, 1.0, "TREND EMA9/50 ▲ CALL · FIRE", 0.0, s), tape, params)
    if PUT in sides and _cross_down(pf, f, ps, s) and c < v:
        return _gate(Signal(PUT, 1.0, "TREND EMA9/50 ▼ PUT · FIRE", 0.0, s), tape, params)
    gap = (s - f) / atr  # positive: fast below slow, a CALL cross is forming
    if gap >= 0:
        return Signal(None, _charge_from_distance(gap, rng), f"TREND ▲ CALL · {gap:.2f} ATR away", gap)
    return Signal(None, _charge_from_distance(-gap, rng), f"TREND ▼ PUT · {-gap:.2f} ATR away", -gap)


def buy_the_dip(tape: Tape, params: dict) -> Signal:
    """Uptrend pullback: price above VWAP, dips at least dip_atr below EMA9, then closes back above EMA9."""
    atr = tape.atr.value or 1e-9
    f, pf = tape.ema_fast.value, tape.prev_ema_fast
    c, pc = tape.last.close, tape.prev.close
    v = tape.vwap.value
    need = float(params.get("dip_atr", 0.5))
    if pf is None or v is None:
        return Signal(None, 0.0, "DIP · warming up")
    if c < v:
        return Signal(None, 0.0, "DIP · below VWAP, no uptrend")
    depth = max(0.0, (pf - tape.prev.low) / atr)  # how far last bar dipped under EMA9
    if depth >= need and _cross_up(pc, c, pf, f):
        return _gate(Signal(CALL, 1.0, "BUY THE DIP ▲ CALL · FIRE", 0.0, f), tape, params)
    charge = _clamp(depth / need) * 0.8
    return Signal(None, charge, f"BUY THE DIP ▲ CALL · dip {depth:.2f}/{need:.2f} ATR", max(need - depth, 0.0))


def orb(tape: Tape, params: dict) -> Signal:
    """Opening-range breakout: close breaks above the first 15 minutes' high -> CALL, below the low -> PUT."""
    atr = tape.atr.value or 1e-9
    sides = params.get("sides", [CALL, PUT])
    if not tape.or_ready:
        return Signal(None, 0.0, f"ORB · building range ({tape.bars_today}/{tape.or_minutes})")
    c, pc = tape.last.close, tape.prev.close
    hi, lo = tape.or_high, tape.or_low
    confirm = float(params.get("confirm_atr", 0.0)) * atr
    if CALL in sides and pc <= hi and c > hi + confirm:
        return _gate(Signal(CALL, 1.0, "ORB break ▲ CALL · FIRE", 0.0, hi), tape, params)
    if PUT in sides and pc >= lo and c < lo - confirm:
        return _gate(Signal(PUT, 1.0, "ORB break ▼ PUT · FIRE", 0.0, lo), tape, params)
    du, dd = (hi - c) / atr, (c - lo) / atr
    if du < 0:
        return Signal(None, 0.0, f"ORB · already {-du:.1f} ATR above the range, break is spent")
    if dd < 0:
        return Signal(None, 0.0, f"ORB · already {-dd:.1f} ATR below the range, break is spent")
    if dd < du and PUT in sides:
        return Signal(None, _charge_from_distance(dd, 2.0), f"ORB break ▼ PUT · {dd:.2f} ATR away", dd)
    return Signal(None, _charge_from_distance(du, 2.0), f"ORB break ▲ CALL · {du:.2f} ATR away", du)


def og(tape: Tape, params: dict) -> Signal:
    """The 'OG' rule: any one trigger is enough (VWAP cross, EMA50 cross or opening-range break),
    as long as the triggers on this bar do not disagree."""
    sub = {**params, "sides": params.get("sides", [CALL, PUT])}
    fired = []
    for name, fn in (("VWAP", vwap_reclaim), ("EMA50", ema50_cross), ("ORB", orb)):
        sig = fn(tape, {**sub, "trend_filter": False, "chop_filter": False, "consensus": False,
                        "min_rel_volume": 0, "min_slope_atr": 0})
        if sig.side:
            fired.append((name, sig))
    if fired:
        sides = {s.side for _, s in fired}
        if len(sides) > 1:
            return Signal(None, 0.9, "OG · mixed triggers, standing down")
        side = fired[0][1].side
        names = "+".join(n for n, _ in fired)
        return _gate(Signal(side, 1.0, f"OG {names} {'▲' if side == CALL else '▼'} {side} · FIRE", 0.0, fired[0][1].line, len(fired)), tape, params)
    best = max((fn(tape, sub) for fn in (vwap_reclaim, ema50_cross, orb)), key=lambda s: s.charge)
    return Signal(None, best.charge, "OG · " + best.label, best.distance_atr)


STRATEGIES = {
    "orb": orb,
    "og": og,
    "ema50_cross": ema50_cross,
    "vwap_reclaim": vwap_reclaim,
    "trend": trend,
    "buy_the_dip": buy_the_dip,
}


def evaluate(name: str, tape: Tape, params: dict) -> Signal:
    if not tape.ready:
        return Signal(None, 0.0, f"{name} · warming up ({tape.bars_today} bars)")
    return STRATEGIES[name](tape, params)

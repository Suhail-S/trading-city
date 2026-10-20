"""Parse the other trader's Discord feed (pasted text) into trades, so the dashboard can line them up with ours.

Expected shape (as pasted from Discord):
    QQQ Trader #1
    🟢 BOUGHT 10× QQQ 719 CALL @ 4.00
    Mon 10/19 · 9:31:04 AM ET
    🔴 SOLD 10× QQQ 719 CALL @ 4.14
    +$140 (+3.5%) · Mon 10/19 · 9:32:50 AM ET
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

TRADER = re.compile(r"^\s*(?P<name>[A-Z]{2,5} Trader(?: #\d+)?)\s*$")
CONTRACT = r"(?P<qty>\d+)\s*[×x]\s*(?P<tk>[A-Z]{1,5})\s+(?P<strike>\d+(?:\.\d+)?)\s+(?P<side>CALL|PUT)(?:\s+exp\s+(?P<exp>\d{1,2}/\d{1,2}(?:/\d{2,4})?))?\s+@\s+\$?(?P<px>\d+(?:\.\d+)?)"
BUY = re.compile(r"BOUGHT\s+" + CONTRACT)
SELL = re.compile(r"SOLD\s+" + CONTRACT)
STAMP = re.compile(r"(?P<dow>Mon|Tue|Wed|Thu|Fri)\s+(?P<m>\d{1,2})/(?P<d>\d{1,2})\s*·\s*(?P<h>\d{1,2}):(?P<mi>\d{2}):(?P<s>\d{2})\s*(?P<ap>AM|PM)\s*ET")
PNL = re.compile(r"(?P<sign>[+−-])\$(?P<amt>[\d,]+)\s*\((?P<rsign>[+−-])(?P<ret>[\d.]+)%\)")


def _stamp(m: re.Match, year: int) -> str:
    h = int(m["h"]) % 12 + (12 if m["ap"] == "PM" else 0)
    return f"{year}-{int(m['m']):02d}-{int(m['d']):02d}T{h:02d}:{m['mi']}:{m['s']}-04:00"


def parse(text: str, year: int | None = None) -> list[dict]:
    year = year or datetime.now().year
    lines = [l.strip() for l in text.splitlines()]
    trades, trader, open_by = [], "?", {}
    for i, line in enumerate(lines):
        t = TRADER.match(line)
        if t:
            trader = t["name"]; continue
        b = BUY.search(line)
        if b:
            st = next((STAMP.search(l) for l in lines[i + 1:i + 3] if STAMP.search(l)), None)
            open_by[trader] = {"trader": trader, "ticker": b["tk"], "strike": float(b["strike"]), "side": b["side"], "qty": int(b["qty"]),
                               "entry_price": float(b["px"]), "entry_ts": _stamp(st, year) if st else None, "exp": b["exp"]}
            continue
        s = SELL.search(line)
        if s and trader in open_by:
            o = open_by.pop(trader)
            pl = next((PNL.search(l) for l in lines[i + 1:i + 3] if PNL.search(l)), None)
            st = next((STAMP.search(l) for l in lines[i + 1:i + 3] if STAMP.search(l)), None)
            pnl = (-1 if pl and pl["sign"] in "−-" else 1) * float(pl["amt"].replace(",", "")) if pl else (float(s["px"]) - o["entry_price"]) * 100 * o["qty"]
            ret = (-1 if pl and pl["rsign"] in "−-" else 1) * float(pl["ret"]) / 100 if pl else float(s["px"]) / o["entry_price"] - 1
            o.update(exit_price=float(s["px"]), exit_ts=_stamp(st, year) if st else None, pnl=round(pnl, 2), ret=round(ret, 4))
            o["day"] = (o["entry_ts"] or o["exit_ts"] or "")[:10]
            if o["entry_ts"] and o["exit_ts"]:
                o["held_sec"] = int((datetime.fromisoformat(o["exit_ts"]) - datetime.fromisoformat(o["entry_ts"])).total_seconds())
            trades.append(o)
    return trades


def save(trades: list[dict], path: Path) -> int:
    """Append new trades (deduplicated on trader + entry time + contract)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    if path.exists():
        for l in path.read_text().splitlines():
            if l.strip():
                t = json.loads(l); seen.add((t["trader"], t.get("entry_ts"), t["ticker"], t["strike"], t["side"]))
    n = 0
    with path.open("a") as f:
        for t in trades:
            k = (t["trader"], t.get("entry_ts"), t["ticker"], t["strike"], t["side"])
            if k in seen:
                continue
            seen.add(k); f.write(json.dumps(t) + "\n"); n += 1
    return n


def load(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text().splitlines() if l.strip()]

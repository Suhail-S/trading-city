"""Tiny dashboard server (stdlib only). Serves dashboard/index.html and a JSON API over the journal.

    DATA_DIR=data/live PORT=8090 python -m tradingcity.server
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from collections import defaultdict
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .journal import Journal
from . import hisfeed

ROOT = Path(__file__).resolve().parent.parent
DASH = ROOT / "dashboard"


def days_summary(trades: list[dict]) -> list[dict]:
    days: dict[str, dict] = {}
    for t in trades:
        d = days.setdefault(t["day"], {"day": t["day"], "pnl": 0.0, "trades": 0, "wins": 0, "workers": defaultdict(float)})
        d["pnl"] += t["pnl"]
        d["trades"] += 1
        d["wins"] += 1 if t["pnl"] > 0 else 0
        d["workers"][t["worker"]] += t["pnl"]
    out = []
    for k in sorted(days):
        d = days[k]
        d["pnl"] = round(d["pnl"], 2)
        d["workers"] = {w: round(v, 2) for w, v in d["workers"].items()}
        out.append(d)
    return out


class Handler(SimpleHTTPRequestHandler):
    journal: Journal

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(DASH), **kw)

    def log_message(self, fmt, *args):  # quieter
        if os.environ.get("VERBOSE"):
            super().log_message(fmt, *args)

    def _json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _telegram(self):
        d = self.journal.root.parent / "telegram"
        try:
            st = json.loads((d / "state.json").read_text())
        except Exception:
            return None
        try:
            st["ledger"] = [json.loads(l) for l in (d / "ledger.jsonl").read_text().splitlines() if l.strip()][-60:][::-1]
        except Exception:
            st["ledger"] = []
        try:
            st["messages"] = [json.loads(l) for l in (d / "messages.jsonl").read_text().splitlines() if l.strip()][-30:][::-1]
        except Exception:
            st["messages"] = []
        return st

    def _momentum(self):
        d = self.journal.root.parent / "momentum"
        try:
            st = json.loads((d / "state.json").read_text())
        except Exception:
            return None
        try:
            tr = [json.loads(l) for l in (d / "trades.jsonl").read_text().splitlines() if l.strip()]
        except Exception:
            tr = []
        st["trades"] = tr[-40:][::-1]
        return st

    def _bars(self):
        p = self.journal.root / "bars.json"
        try:
            return json.loads(p.read_text())
        except Exception:
            return {"day": None, "bars": {}}

    def do_POST(self):
        """Manual controls: POST /api/control {"worker": "QQQ OG" | "all", "action": "pause" | "resume" | "flatten"}"""
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length", "0"))
        try:
            cmd = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            return self._json({"error": "bad json"}, 400)
        if u.path == "/api/telegram":
            return self._json(self._telegram())
        if u.path == "/api/his":
            """Paste of his Discord feed: {"text": "..."} -> parsed and stored, deduplicated."""
            trades = hisfeed.parse(cmd.get("text", ""))
            added = hisfeed.save(trades, self.journal.root.parent / "his" / "trades.jsonl")
            return self._json({"ok": True, "parsed": len(trades), "added": added, "trades": trades})
        if u.path != "/api/control":
            return self._json({"error": "not found"}, 404)
        if cmd.get("action") not in ("pause", "resume", "flatten"):
            return self._json({"error": "action must be pause, resume or flatten"}, 400)
        rec = {"ts": datetime.now(timezone.utc).isoformat(), "worker": cmd.get("worker", "all"), "action": cmd["action"]}
        with (self.journal.root / "commands.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        return self._json({"ok": True, "queued": rec})

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        j = self.journal
        if u.path == "/api/state":
            return self._json(j.read_state())
        if u.path == "/api/trades":
            limit = int(q.get("limit", ["200"])[0])
            return self._json(j.read_trades()[-limit:][::-1])
        if u.path == "/api/events":
            limit = int(q.get("limit", ["100"])[0])
            return self._json(j.read_events(limit)[::-1])
        if u.path == "/api/days":
            return self._json(days_summary(j.read_trades()))
        if u.path == "/api/bars":
            return self._json(self._bars())
        if u.path == "/api/momentum":
            return self._json(self._momentum())
        if u.path == "/api/telegram":
            return self._json(self._telegram())
        if u.path == "/api/his":
            return self._json(hisfeed.load(self.journal.root.parent / "his" / "trades.jsonl")[-400:])
        if u.path == "/api/all":
            trades = j.read_trades()
            return self._json({"state": j.read_state(), "days": days_summary(trades),
                               "trades": trades[-200:][::-1], "events": j.read_events(80)[::-1], "bars": self._bars(), "momentum": self._momentum(),
                               "his": hisfeed.load(self.journal.root.parent / "his" / "trades.jsonl")[-400:], "telegram": self._telegram()})
        if u.path in ("", "/"):
            self.path = "/city.html"   # the 3D city; /index.html is the flat view
        return super().do_GET()


def main():
    data_dir = os.environ.get("DATA_DIR", "data/live")
    port = int(os.environ.get("PORT", "8090"))
    Handler.journal = Journal(data_dir)
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"dashboard on http://0.0.0.0:{port}  (reading {data_dir})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

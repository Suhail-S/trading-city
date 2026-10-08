"""Append-only JSONL journal plus a state snapshot the dashboard reads."""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any


class Journal:
    def __init__(self, root: str | os.PathLike):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.events_path = self.root / "events.jsonl"
        self.trades_path = self.root / "trades.jsonl"
        self.state_path = self.root / "state.json"

    @staticmethod
    def _dump(obj: Any) -> str:
        def default(o):
            if isinstance(o, datetime):
                return o.isoformat()
            return str(o)
        return json.dumps(obj, default=default, ensure_ascii=False)

    def event(self, **rec) -> None:
        with self.events_path.open("a", encoding="utf-8") as f:
            f.write(self._dump(rec) + "\n")

    def trade(self, **rec) -> None:
        with self.trades_path.open("a", encoding="utf-8") as f:
            f.write(self._dump(rec) + "\n")

    def write_state(self, state: dict) -> None:
        tmp = self.state_path.with_suffix(".json.tmp")
        tmp.write_text(self._dump(state), encoding="utf-8")
        os.replace(tmp, self.state_path)

    def _read_jsonl(self, path: Path, limit: int | None = None) -> list[dict]:
        if not path.exists():
            return []
        with path.open(encoding="utf-8") as f:
            lines = [l for l in f.read().splitlines() if l.strip()]
        if limit:
            lines = lines[-limit:]
        return [json.loads(l) for l in lines]

    def read_trades(self) -> list[dict]:
        return self._read_jsonl(self.trades_path)

    def read_events(self, limit: int = 200) -> list[dict]:
        return self._read_jsonl(self.events_path, limit)

    def read_state(self) -> dict:
        if not self.state_path.exists():
            return {}
        return json.loads(self.state_path.read_text(encoding="utf-8"))


class MemoryJournal(Journal):
    """Same interface, nothing touches disk. Used by the parameter sweep."""

    def __init__(self):
        self.events: list[dict] = []
        self.trades: list[dict] = []
        self.state: dict = {}

    def event(self, **rec) -> None:
        self.events.append(rec)

    def trade(self, **rec) -> None:
        self.trades.append(rec)

    def write_state(self, state: dict) -> None:
        self.state = state

    def read_trades(self) -> list[dict]:
        return list(self.trades)

    def read_events(self, limit: int = 200) -> list[dict]:
        return self.events[-limit:]

    def read_state(self) -> dict:
        return self.state

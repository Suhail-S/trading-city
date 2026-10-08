"""Load config/workers.toml into WorkerConfig objects."""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

from .worker import WorkerConfig

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "config" / "workers.toml"


def load(path: str | os.PathLike | None = None) -> tuple[dict, list[WorkerConfig]]:
    """Returns (global settings, worker configs). Per-worker tables inherit from [defaults]."""
    p = Path(path or os.environ.get("WORKERS_CONFIG") or DEFAULT_PATH)
    with p.open("rb") as f:
        raw = tomllib.load(f)
    defaults = raw.get("defaults", {})
    settings = raw.get("settings", {})
    workers = []
    for name, table in raw.get("workers", {}).items():
        merged = {**defaults, **table, "name": name}
        merged["params"] = {**defaults.get("params", {}), **table.get("params", {})}  # params merge, not replace
        workers.append(WorkerConfig.from_dict(merged))
    return settings, workers

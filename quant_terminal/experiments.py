from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import APP_DIR, DB_PATH


class ExperimentStore:
    """Small local metadata catalog. Market candles remain columnar files."""

    def __init__(self, path: Path = DB_PATH):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS experiments (
                id TEXT PRIMARY KEY, created_at TEXT NOT NULL, symbol TEXT NOT NULL,
                interval TEXT NOT NULL, seed INTEGER NOT NULL, requested_count INTEGER NOT NULL,
                status TEXT NOT NULL, config_json TEXT NOT NULL, results_json TEXT NOT NULL)""")

    def _connect(self):
        return sqlite3.connect(self.path)

    def save_campaign(self, symbol: str, interval: str, seed: int, requested_count: int,
                      config: dict[str, Any], results: list[dict[str, Any]], status: str = "completed") -> str:
        experiment_id = str(uuid.uuid4())
        with self._connect() as con:
            con.execute("INSERT INTO experiments VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (experiment_id, datetime.now(timezone.utc).isoformat(), symbol, interval, seed,
                         requested_count, status, json.dumps(config, sort_keys=True),
                         json.dumps(results, default=str)))
        return experiment_id

    def recent(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as con:
            con.row_factory = sqlite3.Row
            return [dict(row) for row in con.execute(
                "SELECT id, created_at, symbol, interval, seed, requested_count, status FROM experiments ORDER BY created_at DESC LIMIT ?",
                (limit,)).fetchall()]

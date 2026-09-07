"""Local, atomic SQLite result persistence."""
from __future__ import annotations
import sqlite3
from pathlib import Path
from kship.models.runtime import RunResult


class RunStore:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self.connect() as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS runs (run_id TEXT PRIMARY KEY, created_at TEXT, payload TEXT NOT NULL)")

    def connect(self):
        return sqlite3.connect(self.path, timeout=20)

    def save(self, result: RunResult):
        with self.connect() as conn:
            conn.execute("INSERT INTO runs VALUES (?,?,?)", (result.run_id, result.created_at.isoformat(), result.model_dump_json()))

    def get(self, run_id: str) -> RunResult:
        with self.connect() as conn:
            row = conn.execute("SELECT payload FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if row is None:
            raise KeyError(run_id)
        return RunResult.model_validate_json(row[0])

    def reviews(self):
        with self.connect() as conn:
            rows = conn.execute("SELECT payload FROM runs ORDER BY created_at DESC LIMIT 200").fetchall()
        return [review for row in rows for review in RunResult.model_validate_json(row[0]).reviews]

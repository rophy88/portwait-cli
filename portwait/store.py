'''SQLite attempt log for portwait runs.'''

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


SCHEMA = '''
create table if not exists attempts (
    id integer primary key autoincrement,
    target text not null,
    attempt integer not null,
    ok integer not null,
    latency_ms real not null,
    error text,
    created_at text not null
);
'''


class AttemptStore:
    def __init__(self, path: str | Path):
        self.path = str(path)
        self._conn = sqlite3.connect(self.path)
        self._conn.execute(SCHEMA)
        self._conn.commit()

    def record(self, target: str, attempt: int, ok: bool, latency_ms: float, error: Optional[str]) -> None:
        self._conn.execute(
            'insert into attempts(target, attempt, ok, latency_ms, error, created_at) values (?, ?, ?, ?, ?, ?)',
            (target, attempt, 1 if ok else 0, float(latency_ms), error, datetime.now(timezone.utc).isoformat()),
        )
        self._conn.commit()

    def recent(self, limit: int = 10) -> list[dict]:
        rows = self._conn.execute(
            'select target, attempt, ok, latency_ms, error, created_at from attempts order by id desc limit ?',
            (max(1, limit),),
        ).fetchall()
        return [
            {
                'target': row[0],
                'attempt': row[1],
                'ok': bool(row[2]),
                'latency_ms': row[3],
                'error': row[4],
                'created_at': row[5],
            }
            for row in rows
        ]

    def close(self) -> None:
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

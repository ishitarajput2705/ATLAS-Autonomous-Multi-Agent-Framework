import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from benchmarking.runner import SuiteResult

_DEFAULT_DB_PATH = Path(__file__).parent.parent / "data" / "benchmarks.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS results (
    model_id TEXT NOT NULL,
    suite_id TEXT NOT NULL,
    suite_version INTEGER NOT NULL,
    capability TEXT NOT NULL,
    score REAL NOT NULL,
    n INTEGER NOT NULL,
    pass_count INTEGER NOT NULL,
    latency_p50_ms REAL NOT NULL,
    cost_usd REAL NOT NULL,
    digest TEXT,
    created_at TEXT NOT NULL,
    PRIMARY KEY (model_id, suite_id)
)
"""


class BenchmarkStore:
    """SQLite (stdlib) persistence for benchmark results, keyed by
    (model_id, suite_id). Structured, TTL'd, numerically aggregated data —
    deliberately NOT ChromaDB, which stays reserved for semantic task
    similarity in memory/chroma_store.py.

    Thread-safe: a store outlives the thread that created it (core/graph.py
    keeps a module-level CapabilityScoreProvider, and FastAPI serves each
    request from a different worker thread), so the connection opts out of
    sqlite3's same-thread check and this class serializes access itself."""

    def __init__(self, db_path: Path = _DEFAULT_DB_PATH) -> None:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        # Reentrant: is_stale() calls get_result() while holding it.
        # ponytail: one connection under one lock; a pool only pays off if
        # benchmark reads ever show up hot in a profile.
        self._lock = threading.RLock()
        with self._lock:
            self._conn.execute(_SCHEMA)
            self._conn.commit()

    def save_result(self, result: SuiteResult, cost_usd: float = 0.0, digest: Optional[str] = None) -> None:
        with self._lock:
            self._conn.execute(
                """INSERT INTO results
                   (model_id, suite_id, suite_version, capability, score, n, pass_count,
                    latency_p50_ms, cost_usd, digest, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(model_id, suite_id) DO UPDATE SET
                     suite_version=excluded.suite_version, capability=excluded.capability,
                     score=excluded.score, n=excluded.n, pass_count=excluded.pass_count,
                     latency_p50_ms=excluded.latency_p50_ms, cost_usd=excluded.cost_usd,
                     digest=excluded.digest, created_at=excluded.created_at""",
                (
                    result.model_id, result.suite_id, result.suite_version, result.capability,
                    result.score, result.n, result.pass_count, result.latency_p50_ms,
                    cost_usd, digest, datetime.now(timezone.utc).isoformat(),
                ),
            )
            self._conn.commit()

    def get_result(self, model_id: str, suite_id: str) -> Optional[dict]:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM results WHERE model_id = ? AND suite_id = ?", (model_id, suite_id),
            ).fetchone()
            if row is None:
                return None
            cols = [d[0] for d in self._conn.execute("SELECT * FROM results LIMIT 0").description]
        return dict(zip(cols, row))

    def is_stale(
        self, model_id: str, suite_id: str, suite_version: int, digest: Optional[str], ttl_days: int,
    ) -> bool:
        existing = self.get_result(model_id, suite_id)
        if existing is None:
            return True
        if existing["suite_version"] != suite_version:
            return True
        if digest is not None and existing["digest"] != digest:
            return True
        created = datetime.fromisoformat(existing["created_at"])
        return datetime.now(timezone.utc) - created > timedelta(days=ttl_days)

    def all_results(self) -> list[dict]:
        with self._lock:
            cols = [d[0] for d in self._conn.execute("SELECT * FROM results LIMIT 0").description]
            rows = self._conn.execute("SELECT * FROM results").fetchall()
        return [dict(zip(cols, r)) for r in rows]

    def close(self) -> None:
        with self._lock:
            self._conn.close()

"""SQLite persistence layer and migrations for Product Background Studio."""

from __future__ import annotations
import json
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional
from app.core.paths import default_paths

logger = logging.getLogger("studio.database")

SCHEMA_SQL = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    applied_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS projects (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    source_path TEXT NOT NULL,
    source_sha256 TEXT NOT NULL,
    source_width INTEGER NOT NULL,
    source_height INTEGER NOT NULL,
    requested_quantity INTEGER NOT NULL DEFAULT 1,
    completed_quantity INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'created',
    settings_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    started_at_utc TEXT,
    finished_at_utc TEXT,
    requested_quantity INTEGER NOT NULL,
    completed_count INTEGER NOT NULL DEFAULT 0,
    failed_count INTEGER NOT NULL DEFAULT 0,
    duplicate_rejected_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'created',
    last_completed_sequence INTEGER NOT NULL DEFAULT 0,
    resume_state_json TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS outputs (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    sequence_number INTEGER NOT NULL,
    created_at_utc TEXT NOT NULL,
    output_path TEXT NOT NULL,
    output_sha256 TEXT NOT NULL,
    background_path TEXT,
    background_sha256 TEXT,
    perceptual_hash TEXT,
    prompt_hash TEXT,
    seed INTEGER,
    verification_status TEXT NOT NULL DEFAULT 'pending',
    duplicate_status TEXT NOT NULL DEFAULT 'accepted',
    processing_seconds REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'completed',
    error_message TEXT,
    UNIQUE(project_id, sequence_number),
    FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id TEXT,
    job_id TEXT,
    output_id TEXT,
    timestamp_utc TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'INFO',
    event_type TEXT NOT NULL,
    message TEXT NOT NULL,
    details_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS model_registry (
    id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    model_name TEXT NOT NULL,
    model_revision TEXT NOT NULL DEFAULT 'main',
    local_path TEXT NOT NULL,
    licence TEXT NOT NULL,
    installed_at_utc TEXT NOT NULL,
    verified_status TEXT NOT NULL DEFAULT 'unverified'
);

CREATE INDEX IF NOT EXISTS idx_jobs_project_id ON jobs(project_id);
CREATE INDEX IF NOT EXISTS idx_outputs_project_id ON outputs(project_id);
CREATE INDEX IF NOT EXISTS idx_events_project_id ON events(project_id);
CREATE INDEX IF NOT EXISTS idx_events_job_id ON events(job_id);
"""

class Database:
    """Thread-safe SQLite database manager."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or default_paths.db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(
            str(self.db_path),
            timeout=30.0,
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    @contextmanager
    def connection(self) -> Generator[sqlite3.Connection, None, None]:
        conn = self._get_connection()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        """Run schema migrations and initialize tables."""
        with self.connection() as conn:
            conn.executescript(SCHEMA_SQL)
            # Record initial migration version
            row = conn.execute("SELECT version FROM schema_migrations WHERE version = 1").fetchone()
            if not row:
                now_utc = datetime.now(timezone.utc).isoformat()
                conn.execute("INSERT INTO schema_migrations (version, applied_at_utc) VALUES (1, ?)", (now_utc,))
        logger.info("Database initialized at %s", self.db_path)

    # Project operations
    def create_project(self, project_data: Dict[str, Any]) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO projects (
                    id, name, created_at_utc, updated_at_utc, source_path,
                    source_sha256, source_width, source_height, requested_quantity,
                    completed_quantity, status, settings_json
                ) VALUES (
                    :id, :name, :created_at_utc, :updated_at_utc, :source_path,
                    :source_sha256, :source_width, :source_height, :requested_quantity,
                    :completed_quantity, :status, :settings_json
                )
                """,
                project_data,
            )

    def get_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
            return dict(row) if row else None

    def list_projects(self) -> List[Dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM projects ORDER BY created_at_utc DESC").fetchall()
            return [dict(r) for r in rows]

    def update_project_progress(self, project_id: str, completed_quantity: int, status: str) -> None:
        now_utc = datetime.now(timezone.utc).isoformat()
        with self.connection() as conn:
            conn.execute(
                """
                UPDATE projects
                SET completed_quantity = ?, status = ?, updated_at_utc = ?
                WHERE id = ?
                """,
                (completed_quantity, status, now_utc, project_id),
            )

    # Job operations
    def create_job(self, job_data: Dict[str, Any]) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO jobs (
                    id, project_id, created_at_utc, started_at_utc, finished_at_utc,
                    requested_quantity, completed_count, failed_count,
                    duplicate_rejected_count, status, last_completed_sequence,
                    resume_state_json
                ) VALUES (
                    :id, :project_id, :created_at_utc, :started_at_utc, :finished_at_utc,
                    :requested_quantity, :completed_count, :failed_count,
                    :duplicate_rejected_count, :status, :last_completed_sequence,
                    :resume_state_json
                )
                """,
                job_data,
            )

    def get_job(self, job_id: str) -> Optional[Dict[str, Any]]:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return dict(row) if row else None

    def get_active_job_for_project(self, project_id: str) -> Optional[Dict[str, Any]]:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM jobs WHERE project_id = ? AND status IN ('running', 'pausing', 'paused', 'queued') ORDER BY created_at_utc DESC LIMIT 1",
                (project_id,)
            ).fetchone()
            return dict(row) if row else None

    def update_job_progress(
        self,
        job_id: str,
        completed_count: int,
        failed_count: int,
        duplicate_rejected_count: int,
        last_seq: int,
        status: str,
        resume_state_json: str = "{}",
    ) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                UPDATE jobs
                SET completed_count = ?, failed_count = ?, duplicate_rejected_count = ?,
                    last_completed_sequence = ?, status = ?, resume_state_json = ?
                WHERE id = ?
                """,
                (completed_count, failed_count, duplicate_rejected_count, last_seq, status, resume_state_json, job_id),
            )

    def update_job_status(self, job_id: str, status: str) -> None:
        now_utc = datetime.now(timezone.utc).isoformat()
        finished_at = now_utc if status in ("completed", "cancelled", "failed") else None
        with self.connection() as conn:
            if finished_at:
                conn.execute(
                    "UPDATE jobs SET status = ?, finished_at_utc = ? WHERE id = ?",
                    (status, finished_at, job_id)
                )
            else:
                conn.execute("UPDATE jobs SET status = ? WHERE id = ?", (status, job_id))

    # Output operations
    def create_output(self, output_data: Dict[str, Any]) -> None:
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO outputs (
                    id, project_id, sequence_number, created_at_utc, output_path,
                    output_sha256, background_path, background_sha256, perceptual_hash,
                    prompt_hash, seed, verification_status, duplicate_status,
                    processing_seconds, status, error_message
                ) VALUES (
                    :id, :project_id, :sequence_number, :created_at_utc, :output_path,
                    :output_sha256, :background_path, :background_sha256, :perceptual_hash,
                    :prompt_hash, :seed, :verification_status, :duplicate_status,
                    :processing_seconds, :status, :error_message
                )
                """,
                output_data,
            )

    def list_outputs_for_project(self, project_id: str) -> List[Dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM outputs WHERE project_id = ? ORDER BY sequence_number ASC",
                (project_id,)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_output_hashes(self, project_id: str) -> List[Dict[str, Any]]:
        """Return perceptual and exact hashes of accepted outputs for duplicate filtering."""
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT background_sha256, perceptual_hash, prompt_hash FROM outputs WHERE project_id = ? AND status = 'completed'",
                (project_id,)
            ).fetchall()
            return [dict(r) for r in rows]

    # Event logging operations
    def log_event(
        self,
        severity: str,
        event_type: str,
        message: str,
        project_id: Optional[str] = None,
        job_id: Optional[str] = None,
        output_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        now_utc = datetime.now(timezone.utc).isoformat()
        details_str = json.dumps(details or {})
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO events (
                    project_id, job_id, output_id, timestamp_utc,
                    severity, event_type, message, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (project_id, job_id, output_id, now_utc, severity, event_type, message, details_str),
            )

    def list_events_for_project(self, project_id: str, limit: int = 200) -> List[Dict[str, Any]]:
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM events WHERE project_id = ? ORDER BY id DESC LIMIT ?",
                (project_id, limit)
            ).fetchall()
            return [dict(r) for r in rows]

# Global database instance
db = Database()


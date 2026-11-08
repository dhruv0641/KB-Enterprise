"""Unit tests for SQLite database operations and relations."""

from pathlib import Path
import pytest
from app.storage.database import Database

def test_database_initialization(tmp_path: Path):
    db_file = tmp_path / "test_studio.sqlite3"
    db = Database(db_file)

    with db.connection() as conn:
        tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        table_names = [t["name"] for t in tables]

    for expected in ["projects", "jobs", "outputs", "events", "schema_migrations"]:
        assert expected in table_names

def test_project_crud(tmp_path: Path):
    db_file = tmp_path / "test_studio.sqlite3"
    db = Database(db_file)

    p_data = {
        "id": "proj_123",
        "name": "Test Project",
        "created_at_utc": "2026-11-08T10:00:00Z",
        "updated_at_utc": "2026-11-08T10:00:00Z",
        "source_path": "C:/fake/path.png",
        "source_sha256": "abcdef123456",
        "source_width": 800,
        "source_height": 600,
        "requested_quantity": 5,
        "completed_quantity": 0,
        "status": "created",
        "settings_json": "{}",
    }
    db.create_project(p_data)

    retrieved = db.get_project("proj_123")
    assert retrieved is not None
    assert retrieved["name"] == "Test Project"
    assert retrieved["requested_quantity"] == 5

    # Update progress
    db.update_project_progress("proj_123", completed_quantity=3, status="in_progress")
    updated = db.get_project("proj_123")
    assert updated["completed_quantity"] == 3
    assert updated["status"] == "in_progress"


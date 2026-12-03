"""Pytest global fixtures ensuring tests never read or mutate user production data."""

from __future__ import annotations
from pathlib import Path
import pytest


@pytest.fixture(autouse=True)
def _isolate_studio_singletons(tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch):
    """Redirect app-wide paths, SQLite DB, and ProjectService to a per-test temp root."""
    sandbox_root = tmp_path_factory.mktemp("studio_sandbox")
    monkeypatch.setenv("PBS_DATA_ROOT", str(sandbox_root))

    from app.core.paths import PathManager
    from app.storage.database import Database
    from app.services.project_service import ProjectService
    import app.core.paths as paths_mod
    import app.core.config as config_mod
    import app.core.logging_config as log_mod
    import app.services.gemini.secret_storage as sec_mod
    import app.storage.database as db_mod
    import app.services.project_service as proj_mod
    import app.services.job_service as job_mod
    import app.ui.pages.dashboard_page as dash_mod
    import app.ui.pages.gallery_page as gal_mod
    import app.ui.pages.logs_page as logs_mod
    import app.ui.pages.new_project_page as new_proj_mod
    import app.ui.pages.projects_page as projs_mod
    import app.ui.pages.queue_page as queue_mod

    sandbox_paths = PathManager(data_root=Path(sandbox_root))
    sandbox_paths.ensure_directories()
    sandbox_db = Database(sandbox_paths.db_path)
    sandbox_proj_svc = ProjectService(path_manager=sandbox_paths)

    for mod in (paths_mod, config_mod, log_mod, sec_mod, db_mod, proj_mod, job_mod, logs_mod):
        if hasattr(mod, "default_paths"):
            monkeypatch.setattr(mod, "default_paths", sandbox_paths)

    for mod in (db_mod, proj_mod, job_mod, dash_mod, gal_mod, projs_mod, queue_mod):
        if hasattr(mod, "db"):
            monkeypatch.setattr(mod, "db", sandbox_db)

    for mod in (proj_mod, job_mod, gal_mod, new_proj_mod, queue_mod):
        if hasattr(mod, "project_service"):
            monkeypatch.setattr(mod, "project_service", sandbox_proj_svc)

    yield sandbox_paths

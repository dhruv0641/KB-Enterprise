"""Path management for Product Background Studio."""

from __future__ import annotations
import os
import sys
from pathlib import Path

def get_app_root() -> Path:
    """Return the application installation or executable directory."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent.resolve()
    return Path(__file__).resolve().parent.parent.parent

def get_default_data_root() -> Path:
    """Return default user data root (under user's Pictures or home folder)."""
    # Allow explicit override via environment variable
    override = os.environ.get("PBS_DATA_ROOT")
    if override:
        return Path(override).resolve()

    # User Pictures folder on Windows
    pictures_dir = Path.home() / "Pictures"
    if pictures_dir.exists():
        return pictures_dir / "ProductBackgroundStudio"
    
    return Path.home() / "ProductBackgroundStudio"

class PathManager:
    """Manages application paths, project directories, model caches and logs."""

    def __init__(self, data_root: Path | None = None) -> None:
        self.data_root = (data_root or get_default_data_root()).resolve()
        self.app_data = self.data_root / "app_data"
        self.db_dir = self.app_data / "database"
        self.db_path = self.db_dir / "studio.sqlite3"
        self.config_dir = self.app_data / "config"
        self.settings_file = self.config_dir / "settings.json"
        self.logs_dir = self.app_data / "logs"
        self.app_log_file = self.logs_dir / "application.log"
        self.gen_log_file = self.logs_dir / "generation.log"
        self.models_dir = self.app_data / "models"
        self.segmentation_models_dir = self.models_dir / "segmentation"
        self.diffusion_models_dir = self.models_dir / "diffusion"
        self.embeddings_models_dir = self.models_dir / "embeddings"
        self.cache_dir = self.app_data / "cache"
        self.secrets_dir = self.app_data / "secrets"
        self.projects_dir = self.data_root / "Projects"
        self.exports_dir = self.data_root / "exports"

    def ensure_directories(self) -> None:
        """Create all required directory structures if they do not exist."""
        for directory in [
            self.data_root,
            self.app_data,
            self.db_dir,
            self.config_dir,
            self.logs_dir,
            self.models_dir,
            self.segmentation_models_dir,
            self.diffusion_models_dir,
            self.embeddings_models_dir,
            self.cache_dir,
            self.secrets_dir,
            self.projects_dir,
            self.exports_dir,
        ]:
            directory.mkdir(parents=True, exist_ok=True)

    def get_project_dir(self, date_str: str, project_id: str, safe_name: str) -> Path:
        """Construct structured path: Projects/YYYY/YYYY-MM/YYYYMMDD_HHMMSS_<SAFE_NAME>_<ID>"""
        # date_str is expected as YYYYMMDD_HHMMSS
        year = date_str[:4] if len(date_str) >= 4 else "misc"
        year_month = f"{date_str[:4]}-{date_str[4:6]}" if len(date_str) >= 6 else "misc"
        folder_name = f"{date_str}_{safe_name}_{project_id}"
        return self.projects_dir / year / year_month / folder_name

# Global default instance
default_paths = PathManager()


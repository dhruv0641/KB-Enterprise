"""Project lifecycle service: project creation, folder management, and input ingestion."""

from __future__ import annotations
import json
import logging
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from PIL import Image

from app.core.config import settings
from app.core.exceptions import ProjectNotFoundError
from app.core.paths import PathManager, default_paths
from app.services.image_service import (
    compute_file_sha256,
    save_image_atomically,
    validate_and_load_image,
)
from app.storage.database import db

logger = logging.getLogger("studio.project")

def sanitize_name(name: str) -> str:
    """Create a safe filesystem folder label from a user name."""
    clean = re.sub(r"[^\w\-_]", "_", name.strip())
    return clean[:32] if clean else "PRODUCT"

class Project:
    """Represents a product background studio project and its directory layout."""

    def __init__(self, project_id: str, root_dir: Path, data: Dict[str, Any]) -> None:
        self.id = project_id
        self.root_dir = root_dir
        self.data = data

        self.input_dir = self.root_dir / "input"
        self.masks_dir = self.root_dir / "masks"
        self.plans_dir = self.root_dir / "plans"
        self.backgrounds_dir = self.root_dir / "backgrounds"
        self.outputs_dir = self.root_dir / "outputs"
        self.reports_dir = self.root_dir / "reports"
        self.logs_dir = self.root_dir / "logs"

        self.source_image_path = self.input_dir / "original_source.png"
        self.mask_path = self.masks_dir / "product_mask.png"
        self.foreground_rgba_path = self.masks_dir / "product_foreground_rgba.png"
        self.mask_preview_path = self.masks_dir / "mask_preview.png"
        self.project_json_path = self.root_dir / "project.json"

    def ensure_layout(self) -> None:
        for d in [
            self.root_dir,
            self.input_dir,
            self.masks_dir,
            self.plans_dir,
            self.backgrounds_dir,
            self.outputs_dir,
            self.reports_dir,
            self.logs_dir,
        ]:
            d.mkdir(parents=True, exist_ok=True)

class ProjectService:
    """Manages project creation, disk persistence, and database tracking."""

    def __init__(self, path_manager: PathManager | None = None) -> None:
        self.paths = path_manager or default_paths

    def create_project(
        self,
        name: str,
        source_image_path: Path,
        requested_quantity: int = 10,
        custom_settings: Optional[Dict[str, Any]] = None,
    ) -> Project:
        """
        Validate input photograph, set up project directories, copy source image byte-for-byte,
        record database entry and project.json manifest.
        """
        now_dt = datetime.now()
        date_folder_str = now_dt.strftime("%Y%m%d_%H%M%S")
        now_utc = datetime.now(timezone.utc).isoformat()

        # Validate input image
        loaded_img, meta = validate_and_load_image(source_image_path)

        project_id = str(uuid.uuid4())[:8]
        safe_label = sanitize_name(name)
        project_dir = self.paths.get_project_dir(date_folder_str, project_id, safe_label)

        project = Project(
            project_id=project_id,
            root_dir=project_dir,
            data={
                "id": project_id,
                "name": name,
                "created_at_utc": now_utc,
                "updated_at_utc": now_utc,
                "source_path": str(project_dir / "input" / "original_source.png"),
                "source_sha256": meta["sha256"],
                "source_width": meta["original_width"],
                "source_height": meta["original_height"],
                "requested_quantity": requested_quantity,
                "completed_quantity": 0,
                "status": "created",
                "settings_json": json.dumps(custom_settings or {}),
            },
        )
        project.ensure_layout()

        # Copy source image losslessly to input/original_source.png
        # Always save as lossless PNG master in project input
        save_image_atomically(loaded_img, project.source_image_path, format="PNG")

        # Save project.json
        with open(project.project_json_path, "w", encoding="utf-8") as f:
            json.dump(project.data, f, indent=2)

        # Record in SQLite
        db.create_project(project.data)
        db.log_event(
            severity="INFO",
            event_type="project_created",
            message=f"Created project '{name}' ({project_id}) with requested quantity {requested_quantity}",
            project_id=project_id,
        )

        logger.info("Project '%s' created at %s", name, project_dir)
        return project

    def get_project(self, project_id: str) -> Project:
        row = db.get_project(project_id)
        if not row:
            raise ProjectNotFoundError(f"Project {project_id} not found in database.")

        source_path = Path(row["source_path"])
        project_dir = source_path.parent.parent
        return Project(project_id=project_id, root_dir=project_dir, data=row)

    def list_projects(self) -> List[Dict[str, Any]]:
        return db.list_projects()

project_service = ProjectService()


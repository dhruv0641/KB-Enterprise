"""Model download and offline cache preparation script."""

from __future__ import annotations
import logging
import os
import sys
from pathlib import Path

# Add root directory to sys.path
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from app.core.paths import default_paths

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger("download_models")

def download_u2net():
    """Preload rembg u2net model into local user cache."""
    logger.info("Checking / downloading u2net ONNX segmentation model...")
    try:
        import rembg
        session = rembg.new_session("u2net")
        logger.info("rembg u2net model is ready.")
        return True
    except Exception as e:
        logger.error("Failed to load u2net model: %s", e)
        return False

def verify_all_models():
    default_paths.ensure_directories()
    u2net_ok = download_u2net()
    logger.info("Model download summary: u2net=%s", u2net_ok)

if __name__ == "__main__":
    verify_all_models()


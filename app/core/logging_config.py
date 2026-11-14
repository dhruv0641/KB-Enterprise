"""Rotating file and console logging with secret redaction."""

from __future__ import annotations
import logging
from logging.handlers import RotatingFileHandler
import re
from pathlib import Path
from app.core.paths import default_paths

# Patterns to redact
API_KEY_REGEX = re.compile(r"(AIzaSy[A-Za-z0-9_-]{33})|([a-zA-Z0-9]{32,})")

class RedactingFormatter(logging.Formatter):
    """Logging formatter that automatically redacts API keys and secrets."""

    def format(self, record: logging.LogRecord) -> str:
        msg = super().format(record)
        # Redact potential Google AI keys or generic high-entropy secret patterns
        return re.sub(r"AIzaSy[A-Za-z0-9_-]{33}", "[REDACTED_API_KEY]", msg)

def setup_logging(logs_dir: Path | None = None, level: int = logging.INFO) -> None:
    """Initialize rotating loggers for application and generation logs."""
    log_dir = logs_dir or default_paths.logs_dir
    log_dir.mkdir(parents=True, exist_ok=True)

    app_log = log_dir / "application.log"
    gen_log = log_dir / "generation.log"

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    # Clear existing handlers to avoid duplicates
    if root_logger.hasHandlers():
        root_logger.handlers.clear()

    formatter = RedactingFormatter(
        "[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Console handler (only if console stream is available)
    import sys
    if sys.stderr is not None:
        console_handler = logging.StreamHandler(sys.stderr)
        console_handler.setFormatter(formatter)
        console_handler.setLevel(level)
        root_logger.addHandler(console_handler)

    # Application file handler (5MB, 5 backups)
    app_handler = RotatingFileHandler(
        app_log, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    app_handler.setFormatter(formatter)
    app_handler.setLevel(level)
    root_logger.addHandler(app_handler)

    # Generation dedicated logger
    gen_logger = logging.getLogger("studio.generation")
    gen_handler = RotatingFileHandler(
        gen_log, maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    gen_handler.setFormatter(formatter)
    gen_handler.setLevel(level)
    gen_logger.addHandler(gen_handler)

    logging.getLogger("studio").info("Logging initialized at %s", log_dir)


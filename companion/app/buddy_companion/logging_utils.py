from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from .config import APP_DIR, LOG_PATH


def configure_logging() -> logging.Logger:
    APP_DIR.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger("buddy_companion")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")

    file_handler = RotatingFileHandler(LOG_PATH, maxBytes=512_000, backupCount=2, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    return logger

from __future__ import annotations

import logging

from config import load_settings
from pipeline import run_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    settings = load_settings()
    processed = run_pipeline(settings)
    logger.info("پایان workflow؛ %s ملک جدید ذخیره شد.", processed)


if __name__ == "__main__":
    main()

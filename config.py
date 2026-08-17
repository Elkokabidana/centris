from __future__ import annotations

import logging
from dataclasses import dataclass
import os

logger = logging.getLogger(__name__)

DEFAULT_SEARCH_URL = (
    "https://www.centris.ca/en/lots~for-sale~terrebonne-terrebonne"
    "?uc=0&sort=None&pageSize=20"
)


@dataclass
class Settings:
    search_url: str
    max_pages: int
    max_listings: int | None
    headless: bool
    delay_seconds: float
    spreadsheet_id: str | None
    worksheet_name: str
    google_credentials: str | None
    csv_output: str
    telegram_bot_token: str
    telegram_chat_id: str
    poll_interval_seconds: int
    seen_store_path: str
    seed_on_first_run: bool


def load_settings() -> Settings:
    max_pages = int(os.getenv("MAX_PAGES", "2"))
    max_listings_raw = os.getenv("MAX_LISTINGS", "").strip()
    max_listings = int(max_listings_raw) if max_listings_raw else None

    return Settings(
        search_url=os.getenv("CENTRIS_SEARCH_URL", DEFAULT_SEARCH_URL),
        max_pages=max_pages,
        max_listings=max_listings,
        headless=os.getenv("HEADLESS", "true").lower() != "false",
        delay_seconds=float(os.getenv("SCRAPE_DELAY_SECONDS", "1.5")),
        spreadsheet_id=os.getenv("GOOGLE_SHEETS_ID") or None,
        worksheet_name=os.getenv("GOOGLE_WORKSHEET_NAME", "Listings"),
        google_credentials=os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON") or None,
        csv_output=os.getenv("CSV_OUTPUT", "centris_export.csv"),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", ""),
        poll_interval_seconds=int(os.getenv("POLL_INTERVAL_SECONDS", "1800")),
        seen_store_path=os.getenv("SEEN_STORE_PATH", "seen_mls.json"),
        seed_on_first_run=os.getenv("SEED_ON_FIRST_RUN", "true").lower() != "false",
    )

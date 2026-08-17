from __future__ import annotations

import logging
from datetime import datetime, timezone

from playwright.sync_api import Page, sync_playwright

from broker_scraper import scrape_broker
from centris_browser import USER_AGENT
from config import Settings
from detail_scraper import scrape_listing_detail
from listing_scraper import collect_all_listings
from sheets_writer import SheetSink

logger = logging.getLogger(__name__)


def map_financial_fields(financial: dict) -> dict[str, str]:
    return {
        "assessment_lot": financial.get("municipal_assessment_lot", ""),
        "assessment_building": financial.get("municipal_assessment_building", ""),
        "assessment_total": financial.get("municipal_assessment_total", ""),
        "tax_municipal_yearly": financial.get("taxes_municipal", ""),
        "tax_school_yearly": financial.get("taxes_school", ""),
        "tax_total_yearly": financial.get("taxes_total", ""),
    }


def build_full_row(page: Page, listing: dict) -> dict | None:
    detail_url = listing.get("detail_url")
    if not detail_url:
        return None

    detail = scrape_listing_detail(page, detail_url)
    broker_profile = detail.get("broker_profile_url")
    broker_extra: dict = {}

    if broker_profile:
        try:
            broker_extra = scrape_broker(page, broker_profile)
        except Exception as exc:
            logger.warning("خطا در صفحه بروکر %s: %s", broker_profile, exc)

    return {
        **listing,
        **map_financial_fields(detail),
        "broker_name": detail.get("broker_name") or broker_extra.get("broker_name_full"),
        "broker_title": detail.get("broker_title") or broker_extra.get("broker_job_title"),
        "broker_office": detail.get("broker_office"),
        "broker_slug_id": detail.get("broker_slug_id") or broker_extra.get("broker_slug_id"),
        "broker_centris_id": detail.get("broker_centris_id") or broker_extra.get("broker_centris_id"),
        "broker_profile_id": detail.get("broker_profile_id") or broker_extra.get("broker_profile_id"),
        "broker_profile_url": broker_profile or broker_extra.get("broker_page_url"),
        "scraped_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
    }


def run_pipeline(settings: Settings) -> int:
    sink = SheetSink(
        spreadsheet_id=settings.spreadsheet_id,
        worksheet_name=settings.worksheet_name,
        credentials_path=settings.google_credentials,
        csv_fallback=settings.csv_output,
    )
    sink.connect()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=settings.headless)
        page = browser.new_page(user_agent=USER_AGENT)
        listings = collect_all_listings(page, settings.search_url, settings.max_pages)
        processed = process_listings(page, listings, settings, sink)
        browser.close()

    return processed


def process_listings(
    page: Page,
    listings: list[dict],
    settings: Settings,
    sink: SheetSink,
) -> int:
    processed = 0
    for listing in listings:
        if settings.max_listings and processed >= settings.max_listings:
            break

        detail_url = listing.get("detail_url")
        if not detail_url:
            continue

        logger.info("جزئیات: %s", detail_url)
        try:
            row = build_full_row(page, listing)
        except Exception as exc:
            logger.error("خطا در جزئیات %s: %s", detail_url, exc)
            continue

        if row and sink.append_row(row):
            processed += 1
            logger.info("ذخیره شد MLS %s", row.get("mls_id"))

        page.wait_for_timeout(int(settings.delay_seconds * 1000))

    return processed

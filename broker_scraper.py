from __future__ import annotations

import logging

from bs4 import BeautifulSoup
from playwright.sync_api import Page

from centris_browser import extract_slug_id_from_path, goto_centris, make_absolute_url

logger = logging.getLogger(__name__)


def load_broker_page(page: Page, url: str) -> None:
    goto_centris(page, url)
    page.wait_for_selector(
        "h1.broker-info__broker-title, .broker-info[data-broker-id]",
        state="attached",
        timeout=30_000,
    )


def parse_broker_page(html: str, page_url: str) -> dict[str, str | None]:
    soup = BeautifulSoup(html, "html.parser")
    info = soup.select_one(".broker-info[data-broker-id]")
    broker_id = info.get("data-broker-id") if info else None
    profile_id = info.get("data-profile-id") if info else None

    courtier_input = soup.select_one("#CourtierCode")
    if not broker_id and courtier_input and courtier_input.has_attr("value"):
        broker_id = courtier_input["value"]

    name_el = soup.select_one("h1.broker-info__broker-title, .broker-info h1")
    title_el = soup.select_one(".broker-info [itemprop='jobTitle']")

    slug_id = extract_slug_id_from_path(page_url)
    if not slug_id:
        canonical = soup.select_one("link[rel='canonical']")
        if canonical and canonical.has_attr("href"):
            slug_id = extract_slug_id_from_path(canonical["href"])

    return {
        "broker_centris_id": broker_id,
        "broker_profile_id": profile_id,
        "broker_name_full": name_el.get_text(strip=True) if name_el else None,
        "broker_job_title": title_el.get_text(strip=True) if title_el else None,
        "broker_slug_id": slug_id,
        "broker_page_url": make_absolute_url(page_url) if page_url.startswith("/") else page_url,
    }


def scrape_broker(page: Page, profile_url: str) -> dict:
    load_broker_page(page, profile_url)
    return parse_broker_page(page.content(), page.url)

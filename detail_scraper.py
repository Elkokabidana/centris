from __future__ import annotations

import logging
import re

from bs4 import BeautifulSoup
from playwright.sync_api import Page

from centris_browser import extract_slug_id_from_path, goto_centris, make_absolute_url

logger = logging.getLogger(__name__)


def load_detail_page(page: Page, url: str) -> None:
    goto_centris(page, url)
    page.wait_for_selector(
        "section.financial-details-container, #broker-card-container",
        timeout=30_000,
    )


def parse_financial_tables(html: str) -> dict[str, str]:
    """
    جدول‌های Municipal assessment و Taxes را از HTML جزئیات ملک استخراج می‌کند.
    """
    soup = BeautifulSoup(html, "html.parser")
    section = soup.select_one("section.financial-details-container")
    if not section:
        return {}

    out: dict[str, str] = {}
    for container in section.select(".financial-details-table-container"):
        title_el = container.select_one(".financial-details-table-section-title")
        if not title_el:
            continue
        section_name = title_el.get_text(strip=True)

        yearly = container.select_one(
            ".financial-details-table--yearly:not([hidden])"
        ) or container.select_one(".financial-details-table:not(.financial-details-table--monthly)")

        if not yearly and section_name.lower() == "taxes":
            yearly = container.select_one(".financial-details-table--yearly")

        table_root = yearly or container
        for row in table_root.select("tr.financial-details-table__row"):
            label_el = row.select_one(".financial-details-table__label")
            value_el = row.select_one(".financial-details-table__value")
            if not label_el or not value_el:
                continue
            label = label_el.get_text(strip=True)
            value = value_el.get_text(strip=True)
            key = _financial_key(section_name, label)
            out[key] = value

    return out


def _financial_key(section: str, label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", f"{section}_{label}".lower()).strip("_")
    return slug


def parse_broker_from_detail(html: str) -> dict[str, str | None]:
    """اطلاعات اولیه بروکر از کارت Listing broker در صفحه ملک."""
    soup = BeautifulSoup(html, "html.parser")
    card = soup.select_one("#broker-card-container .realtor-card")
    broker_info = soup.select_one(
        ".broker-info[data-broker-id], #broker-card-container ~ .broker-info[data-broker-id]"
    ) or soup.select_one(".broker-info[data-broker-id]")

    centris_id = broker_info.get("data-broker-id") if broker_info else None
    profile_id = broker_info.get("data-profile-id") if broker_info else None

    if not card:
        return {
            "broker_name": None,
            "broker_title": None,
            "broker_office": None,
            "broker_profile_url": None,
            "broker_slug_id": None,
            "broker_centris_id": centris_id,
            "broker_profile_id": profile_id,
        }

    link = card.select_one("a.card-link[href*='real-estate-broker']")
    profile_url = make_absolute_url(link["href"]) if link and link.has_attr("href") else None
    slug_id = None
    if link and link.has_attr("href"):
        slug_id = extract_slug_id_from_path(link["href"])

    name_el = card.select_one(".realtor-name")
    title_el = card.select_one(".realtor-type")
    office_el = card.select_one(".office-name")

    return {
        "broker_name": name_el.get_text(strip=True) if name_el else None,
        "broker_title": title_el.get_text(strip=True) if title_el else None,
        "broker_office": office_el.get_text(strip=True) if office_el else None,
        "broker_profile_url": profile_url,
        "broker_slug_id": slug_id,
        "broker_centris_id": centris_id,
        "broker_profile_id": profile_id,
    }


def scrape_listing_detail(page: Page, detail_url: str) -> dict:
    load_detail_page(page, detail_url)
    html = page.content()
    financial = parse_financial_tables(html)
    broker = parse_broker_from_detail(html)
    return {**financial, **broker}

from __future__ import annotations

import logging
import re

from playwright.sync_api import Page

logger = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def dismiss_consent_if_present(page: Page) -> None:
    """بستن بنر کوکی Didomi در صورت نمایش."""
    for selector in (
        "#didomi-notice-agree-button",
        "button.didomi-components-button:not(.didomi-button-disagree)",
    ):
        btn = page.query_selector(selector)
        if btn and btn.is_visible():
            try:
                btn.click(timeout=3000)
                page.wait_for_timeout(500)
                return
            except Exception:
                logger.debug("Could not click consent button %s", selector)


def goto_centris(page: Page, url: str) -> None:
    page.goto(url, wait_until="domcontentloaded", timeout=90_000)
    dismiss_consent_if_present(page)
    try:
        page.wait_for_load_state("networkidle", timeout=15_000)
    except Exception:
        pass


def make_absolute_url(href: str | None) -> str | None:
    if not href:
        return None
    if href.startswith("http"):
        return href
    return f"https://www.centris.ca{href}"


def extract_slug_id_from_path(path: str) -> str | None:
    """مثال: .../h5285 -> h5285"""
    match = re.search(r"/(h\d+)\s*$", path.rstrip("/"))
    return match.group(1) if match else None

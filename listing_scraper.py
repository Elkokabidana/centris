from __future__ import annotations

import logging
import re

from bs4 import BeautifulSoup
from playwright.sync_api import Page

from centris_browser import dismiss_consent_if_present, goto_centris, make_absolute_url

logger = logging.getLogger(__name__)


def load_search_page(page: Page, url: str) -> None:
    goto_centris(page, url)
    page.wait_for_selector("div.property-thumbnail-item", timeout=30_000)


def parse_listing_cards(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    results = []
    cards = soup.select("div.property-thumbnail-item")

    for card in cards:
        try:
            item: dict = {
                "bedrooms": None,
                "bathrooms": None,
                "living_area": None,
            }

            link_tag = (
                card.select_one("a.a-more-detail[data-mlsnumber]")
                or card.select_one("a.property-thumbnail-summary-link")
                or card.select_one("a.a-more-detail")
            )
            item["detail_url"] = (
                make_absolute_url(link_tag["href"]) if link_tag and link_tag.has_attr("href") else None
            )

            if link_tag and link_tag.has_attr("data-mlsnumber"):
                item["mls_id"] = link_tag["data-mlsnumber"]
            else:
                sku = card.select_one("[itemprop='sku']")
                item["mls_id"] = sku.get("content") if sku and sku.has_attr("content") else None

            if not item.get("mls_id"):
                fav = card.select_one(".property-favorite[data-listing-id]")
                if fav and fav.has_attr("data-listing-id"):
                    item["mls_id"] = fav["data-listing-id"]

            type_tag = card.select_one(".category")
            item["property_type"] = type_tag.get_text(strip=True) if type_tag else None

            addr_parts = [
                el.get_text(strip=True)
                for el in card.select(".address div")
                if el.get_text(strip=True)
            ]
            item["address"] = ", ".join(addr_parts) if addr_parts else None

            price_meta = card.select_one("meta[itemprop='price']")
            if price_meta and price_meta.has_attr("content"):
                item["price"] = price_meta["content"]
            else:
                price_tag = card.select_one(".price span")
                item["price"] = _clean_price(price_tag.get_text(strip=True)) if price_tag else None

            for feat in card.select(".features > div"):
                text = feat.get_text(strip=True).lower()
                if "bedroom" in text or " ch." in text or text.endswith(" cac"):
                    item["bedrooms"] = _extract_number(text)
                elif "bath" in text or "sdb" in text or " washroom" in text:
                    item["bathrooms"] = _extract_number(text)
                elif "sqft" in text or "sq.ft" in text or "m²" in text or "pi²" in text:
                    item["living_area"] = feat.get_text(strip=True)
                elif "land-area" in " ".join(feat.get("class", [])):
                    item["living_area"] = feat.get_text(strip=True)

            results.append(item)

        except Exception as e:
            logger.warning("خطا در پارس یک کارت ملک: %s", e)
            continue

    return results


def go_to_next_results_page(page: Page) -> bool:
    next_li = page.query_selector("ul.pager li.next:not(.inactive) a")
    if not next_li:
        return False

    dismiss_consent_if_present(page)

    try:
        next_li.click(timeout=10_000)
    except Exception:
        logger.warning("کلیک عادی روی 'صفحه بعد' ناموفق بود؛ تلاش با force.")
        dismiss_consent_if_present(page)
        next_li.click(force=True, timeout=10_000)

    page.wait_for_selector("div.property-thumbnail-item", timeout=30_000)
    try:
        page.wait_for_load_state("networkidle", timeout=15_000)
    except Exception:
        pass
    return True


def collect_all_listings(page: Page, start_url: str, max_pages: int) -> list[dict]:
    load_search_page(page, start_url)
    all_items: list[dict] = []
    seen_mls: set[str] = set()

    for page_num in range(1, max_pages + 1):
        items = parse_listing_cards(page.content())
        for item in items:
            mls = item.get("mls_id")
            if mls and mls in seen_mls:
                continue
            if mls:
                seen_mls.add(mls)
            all_items.append(item)

        logger.info("صفحه %s: %s کارت", page_num, len(items))
        if page_num >= max_pages:
            break
        if not go_to_next_results_page(page):
            break

    return all_items


def _clean_price(raw: str) -> str:
    return raw.replace("$", "").replace(",", "").strip()


def _extract_number(text: str) -> str | None:
    match = re.search(r"\d+", text)
    return match.group(0) if match else None
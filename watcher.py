from __future__ import annotations

import logging
import time

from playwright.sync_api import sync_playwright

from centris_browser import USER_AGENT
from config import Settings, load_settings
from listing_scraper import collect_all_listings
from pipeline import build_full_row
from seen_store import SeenStore
from sheets_writer import SheetSink
from telegram_notifier import TelegramNotifier

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


def find_new_listings(listings: list[dict], store: SeenStore) -> list[dict]:
    new_items: list[dict] = []
    for listing in listings:
        mls = (listing.get("mls_id") or "").strip()
        if not mls or store.contains(mls):
            continue
        new_items.append(listing)
    return new_items


def seed_store(listings: list[dict], store: SeenStore) -> None:
    mls_ids = [(item.get("mls_id") or "").strip() for item in listings]
    store.add_many([m for m in mls_ids if m])
    store.mark_seeded()
    store.save()
    logger.info(
        "اولین اجرا: %s MLS ثبت شد. از این به بعد فقط ملک جدید نوتیف می‌شود.",
        store.count(),
    )


def run_watch_cycle(settings: Settings, store: SeenStore, notifier: TelegramNotifier) -> int:
    sink = SheetSink(
        spreadsheet_id=settings.spreadsheet_id,
        worksheet_name=settings.worksheet_name,
        credentials_path=settings.google_credentials,
        csv_fallback=settings.csv_output,
    )
    sink.connect()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=settings.headless)
        try:
            page = browser.new_page(user_agent=USER_AGENT)

            listings = collect_all_listings(page, settings.search_url, settings.max_pages)
            logger.info("%s ملک در نتایج جستجو دیده شد.", len(listings))

            if store.is_empty() and settings.seed_on_first_run:
                seed_store(listings, store)
                return 0

            new_listings = find_new_listings(listings, store)
            if not new_listings:
                logger.info("ملک جدیدی پیدا نشد.")
                return 0

            logger.info("%s ملک جدید پیدا شد.", len(new_listings))
            notified = 0

            for listing in new_listings:
                mls = (listing.get("mls_id") or "").strip()
                if not mls:
                    continue

                scrape_ok = False
                try:
                    row = build_full_row(page, listing)
                    if row:
                        sink.append_row(row)
                    scrape_ok = True
                except Exception as exc:
                    logger.error("خطا در scrape ملک جدید %s: %s", mls, exc)

                if notifier.enabled():
                    if notifier.notify_new_listing(listing):
                        logger.info("Telegram نوتیف MLS %s ارسال شد.", mls)
                        notified += 1
                    else:
                        logger.warning("ارسال نوتیف Telegram برای MLS %s ناموفق بود.", mls)
                else:
                    logger.warning("Telegram خاموش است؛ MLS %s فقط scrape می‌شود.", mls)

                if scrape_ok:
                    store.add(mls)
                    store.save()
                else:
                    logger.warning(
                        "MLS %s در seen store ثبت نشد؛ در اجرای بعدی دوباره تلاش می‌شود.",
                        mls,
                    )

                page.wait_for_timeout(int(settings.delay_seconds * 1000))

            logger.info("چرخه watcher: %s نوتیف، %s ملک جدید.", notified, len(new_listings))
            return len(new_listings)
        finally:
            browser.close()


def run_watcher(settings: Settings, *, once: bool = False) -> None:
    if not settings.telegram_bot_token or not settings.telegram_chat_id:
        logger.warning(
            "TELEGRAM_BOT_TOKEN یا TELEGRAM_CHAT_ID تنظیم نشده؛ "
            "فقط scrape انجام می‌شود بدون پیام."
        )

    store = SeenStore(path=settings.seen_store_path, csv_bootstrap=settings.csv_output)
    store.load()
    notifier = TelegramNotifier(settings.telegram_bot_token, settings.telegram_chat_id)

    if once:
        run_watch_cycle(settings, store, notifier)
        return

    logger.info(
        "Watcher شروع شد؛ هر %s ثانیه یکبار چک می‌شود. Ctrl+C برای توقف.",
        settings.poll_interval_seconds,
    )

    while True:
        try:
            run_watch_cycle(settings, store, notifier)
        except KeyboardInterrupt:
            raise
        except Exception as exc:
            logger.exception("خطا در چرخه watcher: %s", exc)
            if notifier.enabled():
                notifier.send_message(f"⚠️ <b>Centris watcher error</b>\n<pre>{exc}</pre>")

        logger.info("منتظر %s ثانیه...", settings.poll_interval_seconds)
        time.sleep(settings.poll_interval_seconds)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Centris watcher — نوتیف Telegram برای ملک جدید")
    parser.add_argument("--once", action="store_true", help="فقط یک بار اجرا (تست)")
    args = parser.parse_args()

    settings = load_settings()
    run_watcher(settings, once=args.once)


if __name__ == "__main__":
    main()
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.parse
import urllib.request

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"


class TelegramNotifier:
    def __init__(self, bot_token: str, chat_id: str) -> None:
        self.bot_token = bot_token.strip()
        self.chat_id = str(chat_id).strip()

    def enabled(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    def _call(self, method: str, payload: dict) -> dict:
        url = TELEGRAM_API.format(token=self.bot_token, method=method)
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def send_message(self, text: str, *, disable_preview: bool = False) -> bool:
        if not self.enabled():
            logger.warning("Telegram تنظیم نشده؛ پیام ارسال نشد.")
            return False
        try:
            result = self._call(
                "sendMessage",
                {
                    "chat_id": self.chat_id,
                    "text": text,
                    "parse_mode": "HTML",
                    "disable_web_page_preview": disable_preview,
                },
            )
            if not result.get("ok"):
                logger.error("Telegram error: %s", result)
                return False
            return True
        except urllib.error.HTTPError as exc:
            logger.error("Telegram HTTP error: %s %s", exc.code, exc.read().decode())
            return False
        except Exception as exc:
            logger.error("Telegram send failed: %s", exc)
            return False

    def notify_new_listing(self, listing: dict) -> bool:
        price = listing.get("price") or "—"
        if str(price).isdigit():
            price = f"${int(price):,}"

        lines = [
            "🏠 <b>ملک جدید در Centris</b>",
            "",
            f"<b>نوع:</b> { _esc(listing.get('property_type') or '—') }",
            f"<b>آدرس:</b> { _esc(listing.get('address') or '—') }",
            f"<b>قیمت:</b> { _esc(str(price)) }",
            f"<b>MLS:</b> { _esc(listing.get('mls_id') or '—') }",
        ]
        if listing.get("living_area"):
            lines.append(f"<b>متراژ:</b> { _esc(listing['living_area']) }")
        if listing.get("detail_url"):
            lines.append("")
            lines.append(f"<a href=\"{listing['detail_url']}\">مشاهده در Centris</a>")

        return self.send_message("\n".join(lines))


def _esc(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )

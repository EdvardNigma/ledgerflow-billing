import logging
import httpx

from app.core.config import settings

logger = logging.getLogger("ledgerflow.notifier")

async def send_telegram_notification(telegram_id: int | None, text: str) -> None:
    if not telegram_id or not settings.TELEGRAM_BOT_TOKEN:
        return

    url = f"https://telegram.org{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": telegram_id, "text": text, "parse_mode": "HTML"}

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(url, json=payload)
            if response.status_code != 200:
                logger.warning("Telegram API returned %s: %s", response.status_code, response.text)
    except Exception as exc:
        logger.warning("Failed to send Telegram notification: %s", exc)

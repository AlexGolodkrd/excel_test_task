# Отправка уведомления в Telegram после формирования отчета.
# Настройка через переменные окружения (см. README):
#   TELEGRAM_BOT_TOKEN - токен бота, полученный у @BotFather
#   TELEGRAM_CHAT_ID   - ID чата/пользователя/канала
# Если переменные не заданы - отправка тихо пропускается, это не
# должно ронять основной пайплайн формирования отчета.
from __future__ import annotations

import logging
import os

import httpx

logger = logging.getLogger("orders_report")

TELEGRAM_API_URL = "https://api.telegram.org/bot{token}/sendMessage"


def send_telegram_notification(message: str, timeout: float = 10.0) -> bool:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")

    if not token or not chat_id:
        logger.warning(
            "Telegram-уведомление не отправлено: не заданы переменные окружения "
            "TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID"
        )
        return False

    url = TELEGRAM_API_URL.format(token=token)
    try:
        response = httpx.post(
            url,
            json={"chat_id": chat_id, "text": message, "parse_mode": "HTML"},
            timeout=timeout,
        )
        response.raise_for_status()
        logger.info("Telegram-уведомление успешно отправлено (chat_id=%s)", chat_id)
        return True
    except httpx.HTTPStatusError as exc:
        logger.error("Telegram API вернул ошибку %s: %s", exc.response.status_code, exc.response.text)
        return False
    except httpx.RequestError as exc:
        logger.error("Не удалось соединиться с Telegram API: %s", exc)
        return False

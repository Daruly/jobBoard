import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from app.bot.config import TELEGRAM_ADMIN_IDS

logger = logging.getLogger(__name__)


class WhitelistMiddleware(BaseMiddleware):
    """Drops every update whose Telegram user_id is not in TELEGRAM_ADMIN_IDS.

    No reply is sent — silence avoids giving outsiders a signal that the
    bot exists. Drops are logged at WARNING so unauthorized attempts are
    still visible in Railway logs.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if user is None or user.id not in TELEGRAM_ADMIN_IDS:
            logger.warning(
                "bot: dropped update from unauthorized user_id=%s",
                getattr(user, "id", None),
            )
            return None
        return await handler(event, data)

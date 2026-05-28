import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.base import DefaultKeyBuilder
from aiogram.fsm.storage.redis import RedisStorage

from app.bot.auth import WhitelistMiddleware
from app.bot.config import TELEGRAM_BOT_TOKEN
from app.bot.handlers import applications as apps_handlers
from app.bot.handlers import common as common_handlers
from app.bot.handlers import jobs as jobs_handlers
from app.bot.handlers import stats as stats_handlers
from app.config import REDIS_URL

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("app.bot")


async def main() -> None:
    # `tg:fsm` prefix keeps FSM keys out of the auth:* / jobs:* / stats:*
    # namespace used by the FastAPI app on the same Redis instance.
    storage = RedisStorage.from_url(
        REDIS_URL,
        key_builder=DefaultKeyBuilder(prefix="tg:fsm"),
    )
    dp = Dispatcher(storage=storage)

    middleware = WhitelistMiddleware()
    dp.message.outer_middleware(middleware)
    dp.callback_query.outer_middleware(middleware)

    dp.include_routers(
        common_handlers.router,
        jobs_handlers.router,
        apps_handlers.router,
        stats_handlers.router,
    )

    bot = Bot(
        token=TELEGRAM_BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    logger.info("bot: polling started")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())

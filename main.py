import asyncio
import logging

from aiogram import Bot, Dispatcher

from config import TELEGRAM_TOKEN
from handlers import router
from http_server import start_http_server

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def main():
    logger.info("Starting bar bot")

    bot = Bot(token=TELEGRAM_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)

    await bot.delete_webhook(drop_pending_updates=True)

    await asyncio.gather(
        start_http_server(),
        dp.start_polling(bot),
    )

if __name__ == "__main__":
    asyncio.run(main())

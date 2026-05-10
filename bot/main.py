import asyncio
import logging
from aiogram import Bot, Dispatcher
from bot.config import BOT_TOKEN
from bot.handlers import start, admin, subscription
from bot.middlewares.check_sub import CheckSubscriptionMiddleware
from bot.database import init_db

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

async def main():
    # Initialize Database
    await init_db()
    logger.info("Database initialized.")

    # Initialize Bot and Dispatcher
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()

    # Register Middlewares
    dp.message.middleware(CheckSubscriptionMiddleware())

    # Register Routers
    dp.include_router(start.router)
    dp.include_router(admin.router)
    dp.include_router(subscription.router)

    # Start Polling
    logger.info("Bot started and polling...")
    try:
        await dp.start_polling(bot)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped.")

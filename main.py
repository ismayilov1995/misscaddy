import asyncio
import logging
import os

from dotenv import load_dotenv
from telegram.ext import ApplicationBuilder, MessageHandler, filters

from bot.db import create_tables, init_db
from bot.handlers import handle_message
from bot.scheduler import start_scheduler

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def post_init(application):
    start_scheduler(application.bot)


def main() -> None:
    token = os.environ["TELEGRAM_BOT_TOKEN"]

    init_db()
    asyncio.get_event_loop().run_until_complete(create_tables())
    logger.info("Database tables ensured")

    app = (
        ApplicationBuilder()
        .token(token)
        .post_init(post_init)
        .build()
    )

    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.GROUPS, handle_message)
    )

    logger.info("Starting bot (polling)...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()

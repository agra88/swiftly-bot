"""
Swiftly Agency — Client Document Portal Bot
Entry point. Registers all handlers and starts polling.
"""

import logging
import asyncio
from telegram.ext import Application, CommandHandler
from config import TELEGRAM_BOT_TOKEN
from services.database import init_db
from handlers.client import get_client_conversation, get_client_callbacks
from handlers.admin import get_admin_conversations, get_admin_commands
from utils.notifications import send_release_notifications

logging.basicConfig(
    format="%(asctime)s — %(name)s — %(levelname)s — %(message)s",
    level=logging.INFO
)
log = logging.getLogger(__name__)


async def post_init(app: Application):
    """Run after bot starts — initialise DB and schedule jobs."""
    await init_db()
    log.info("Database initialised.")

    # Schedule notification check every 5 minutes
    app.job_queue.run_repeating(
        callback=lambda ctx: send_release_notifications(ctx.bot),
        interval=300,
        first=10,
        name="release_notifications"
    )
    log.info("Notification job scheduled.")


def main():
    app = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    # ── Client flows ────────────────────────────────────────────────────────
    app.add_handler(get_client_conversation())
    for handler in get_client_callbacks():
        app.add_handler(handler)

    # /files command (re-usable after auth)
    from handlers.client import files_command
    app.add_handler(CommandHandler("files", files_command))

    # ── Admin flows ─────────────────────────────────────────────────────────
    for conv in get_admin_conversations():
        app.add_handler(conv)
    for handler in get_admin_commands():
        app.add_handler(handler)

    log.info("Swiftly bot starting...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()

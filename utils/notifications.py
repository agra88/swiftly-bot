"""
Push notification system.
Runs on a schedule — checks for newly released documents
and notifies the client's linked Telegram accounts.
"""

import logging
from telegram import Bot
from services import database as db
from config import PHASES, PHASE_EMOJIS

log = logging.getLogger(__name__)


async def send_release_notifications(bot: Bot):
    """
    Called by the job queue every 5 minutes.
    Finds released-but-not-notified documents and messages the client.
    """
    pending = await db.get_unnotified_released()
    if not pending:
        return

    # Group by client so we send one message per client, not one per document
    by_client: dict[int, list] = {}
    for doc in pending:
        by_client.setdefault(doc["client_id"], []).append(doc)

    for client_id, docs in by_client.items():
        # Get the telegram IDs linked to this client
        client = await db.get_client_by_id(client_id)
        if not client or not client.get("telegram_ids"):
            continue

        telegram_ids = [
            int(x) for x in client["telegram_ids"].split(",") if x.strip()
        ]

        # Build notification message
        if len(docs) == 1:
            d = docs[0]
            phase_label = PHASES.get(d["phase"], "")
            phase_emoji = PHASE_EMOJIS.get(d["phase"], "📄")
            text = (
                f"📬 *New document available*\n\n"
                f"{phase_emoji} *{d['title']}*\n"
                f"_{phase_label}_\n\n"
                f"Use /files to download."
            )
        else:
            lines = [f"📬 *{len(docs)} new documents available*\n"]
            for d in docs:
                emoji = PHASE_EMOJIS.get(d["phase"], "📄")
                lines.append(f"{emoji} {d['title']}")
            lines.append("\nUse /files to download.")
            text = "\n".join(lines)

        # Send to each linked Telegram user
        for tg_id in telegram_ids:
            try:
                await bot.send_message(
                    chat_id=tg_id,
                    text=text,
                    parse_mode="Markdown"
                )
                log.info(f"Notified telegram_id={tg_id} about {len(docs)} doc(s) for client={client_id}")
            except Exception as e:
                log.warning(f"Failed to notify telegram_id={tg_id}: {e}")

        # Mark all these docs as notified
        for d in docs:
            await db.mark_notified(d["id"])

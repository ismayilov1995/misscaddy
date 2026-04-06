import logging
import os
from datetime import datetime, timezone

from telegram import Update
from telegram.ext import ContextTypes

from bot import ai, memory
from bot.db import get_session

logger = logging.getLogger(__name__)


def _is_mention(text: str, persona_name: str) -> bool:
    bot_username = os.environ.get("BOT_USERNAME", "misscaddybot").lower()
    text_lower = text.lower()
    return (
        f"@{bot_username}" in text_lower
        or persona_name.lower() in text_lower
    )


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    chat = update.effective_chat

    if not message or not message.text:
        return

    text = message.text
    sender = message.from_user
    if not sender:
        return

    sender_name = sender.full_name or sender.username or str(sender.id)
    sender_username = sender.username

    async with get_session() as session:
        group = await memory.get_or_create_group(
            session, telegram_id=chat.id, title=chat.title or str(chat.id)
        )
        persona = await memory.get_persona(session, group.id)

        replied_to_id = None
        if message.reply_to_message:
            replied_to_id = message.reply_to_message.message_id

        await memory.save_message(
            session,
            group_id=group.id,
            telegram_message_id=message.message_id,
            sender_id=sender.id,
            sender_name=sender_name,
            sender_username=sender_username,
            text=text,
            is_bot=False,
            replied_to_id=replied_to_id,
            sent_at=message.date.replace(tzinfo=timezone.utc) if message.date else None,
        )
        await session.commit()

        if persona is None:
            return

        # Determine if bot should reply
        should_reply = False

        if _is_mention(text, persona.name):
            should_reply = True
        elif message.reply_to_message and message.reply_to_message.from_user:
            bot_username = os.environ.get("BOT_USERNAME", "misscaddybot").lower()
            replied_user = message.reply_to_message.from_user.username or ""
            if replied_user.lower() == bot_username:
                should_reply = True

        if not should_reply:
            return

        recent = await memory.get_recent_messages(session, group.id, persona.context_window)

    try:
        reply_text = await ai.generate_reply(persona, recent, text)
    except Exception:
        logger.exception("Failed to generate reply for group %s", chat.id)
        return

    sent = await message.reply_text(reply_text)

    async with get_session() as session:
        group = await memory.get_group_by_telegram_id(session, chat.id)
        if group:
            bot_user = context.bot
            await memory.save_message(
                session,
                group_id=group.id,
                telegram_message_id=sent.message_id,
                sender_id=bot_user.id,
                sender_name=persona.name,
                sender_username=os.environ.get("BOT_USERNAME"),
                text=reply_text,
                is_bot=True,
                sent_at=datetime.now(timezone.utc),
            )
            await session.commit()

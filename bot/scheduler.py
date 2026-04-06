import logging
import os
import random
from datetime import datetime, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from telegram import Bot

from bot import ai, memory
from bot.db import get_session

logger = logging.getLogger(__name__)

_scheduler: AsyncIOScheduler | None = None


async def _auto_message_job(bot: Bot) -> None:
    async with get_session() as session:
        pairs = await memory.get_active_groups_with_persona(session)

    for group, persona in pairs:
        try:
            async with get_session() as session:
                recent = await memory.get_recent_messages(session, group.id, persona.context_window)

            text = await ai.generate_auto_message(persona, recent)
            sent = await bot.send_message(chat_id=group.telegram_id, text=text)

            async with get_session() as session:
                g = await memory.get_group_by_telegram_id(session, group.telegram_id)
                if g:
                    await memory.save_message(
                        session,
                        group_id=g.id,
                        telegram_message_id=sent.message_id,
                        sender_id=bot.id,
                        sender_name=persona.name,
                        sender_username=os.environ.get("BOT_USERNAME"),
                        text=text,
                        is_bot=True,
                        sent_at=datetime.now(timezone.utc),
                    )
                    await session.commit()

            logger.info("Auto-message sent to group %s", group.telegram_id)
        except Exception:
            logger.exception("Failed to send auto-message to group %s", group.telegram_id)

        # Random delay before next group to feel more natural
        await _random_reschedule(bot, group, persona)


async def _random_reschedule(bot: Bot, group, persona) -> None:
    """Reschedule the next auto-message for this group with a random interval."""
    # The main job runs on a fixed short tick; we track next-send times via the
    # scheduler itself by adding one-off delayed jobs per group.
    pass  # Handled via the fixed interval approach in start_scheduler


def start_scheduler(bot: Bot) -> AsyncIOScheduler:
    global _scheduler
    _scheduler = AsyncIOScheduler()

    # Use a fixed tick of 1 minute. The actual send decision is based on
    # random per-group timers tracked in a simple in-memory dict.
    _scheduler.add_job(
        _tick,
        trigger="interval",
        minutes=1,
        args=[bot],
        id="auto_message_tick",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("Scheduler started")
    return _scheduler


# Per-group next-send timestamps (in-memory, resets on restart which is fine)
_next_send: dict[int, datetime] = {}


async def _tick(bot: Bot) -> None:
    now = datetime.now(timezone.utc)

    async with get_session() as session:
        pairs = await memory.get_active_groups_with_persona(session)

    for group, persona in pairs:
        next_time = _next_send.get(group.id)

        if next_time is None:
            # First tick: schedule next send randomly
            delay_minutes = random.randint(
                persona.auto_message_interval_min, persona.auto_message_interval_max
            )
            from datetime import timedelta
            _next_send[group.id] = now + timedelta(minutes=delay_minutes)
            logger.debug(
                "Group %s: first auto-message scheduled in %d min", group.telegram_id, delay_minutes
            )
            continue

        if now < next_time:
            continue

        # Time to send
        try:
            async with get_session() as session:
                recent = await memory.get_recent_messages(session, group.id, persona.context_window)

            text = await ai.generate_auto_message(persona, recent)
            sent = await bot.send_message(chat_id=group.telegram_id, text=text)

            async with get_session() as session:
                g = await memory.get_group_by_telegram_id(session, group.telegram_id)
                if g:
                    await memory.save_message(
                        session,
                        group_id=g.id,
                        telegram_message_id=sent.message_id,
                        sender_id=bot.id,
                        sender_name=persona.name,
                        sender_username=os.environ.get("BOT_USERNAME"),
                        text=text,
                        is_bot=True,
                        sent_at=datetime.now(timezone.utc),
                    )
                    await session.commit()

            logger.info("Auto-message sent to group %s", group.telegram_id)
        except Exception:
            logger.exception("Failed auto-message for group %s", group.telegram_id)

        # Schedule next send
        delay_minutes = random.randint(
            persona.auto_message_interval_min, persona.auto_message_interval_max
        )
        from datetime import timedelta
        _next_send[group.id] = now + timedelta(minutes=delay_minutes)
        logger.debug(
            "Group %s: next auto-message in %d min", group.telegram_id, delay_minutes
        )

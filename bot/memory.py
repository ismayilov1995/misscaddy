from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.models import Group, Message, Persona


async def get_or_create_group(session: AsyncSession, telegram_id: int, title: str) -> Group:
    result = await session.execute(select(Group).where(Group.telegram_id == telegram_id))
    group = result.scalar_one_or_none()
    if group is None:
        group = Group(telegram_id=telegram_id, title=title)
        session.add(group)
        await session.flush()
    elif group.title != title:
        group.title = title
    return group


async def get_group_by_telegram_id(session: AsyncSession, telegram_id: int) -> Group | None:
    result = await session.execute(select(Group).where(Group.telegram_id == telegram_id))
    return result.scalar_one_or_none()


async def get_persona(session: AsyncSession, group_id: int) -> Persona | None:
    result = await session.execute(select(Persona).where(Persona.group_id == group_id))
    return result.scalar_one_or_none()


async def save_message(
    session: AsyncSession,
    group_id: int,
    telegram_message_id: int,
    sender_id: int,
    sender_name: str,
    text: str,
    is_bot: bool = False,
    sender_username: str | None = None,
    replied_to_id: int | None = None,
    sent_at: datetime | None = None,
) -> Message:
    msg = Message(
        group_id=group_id,
        telegram_message_id=telegram_message_id,
        sender_id=sender_id,
        sender_name=sender_name,
        sender_username=sender_username,
        text=text,
        is_bot=is_bot,
        replied_to_id=replied_to_id,
        sent_at=sent_at or datetime.now(timezone.utc),
    )
    session.add(msg)
    await session.flush()
    return msg


async def get_recent_messages(session: AsyncSession, group_id: int, limit: int) -> list[Message]:
    result = await session.execute(
        select(Message)
        .where(Message.group_id == group_id)
        .order_by(Message.sent_at.desc())
        .limit(limit)
    )
    messages = result.scalars().all()
    return list(reversed(messages))


async def get_active_groups_with_persona(session: AsyncSession) -> list[tuple[Group, Persona]]:
    result = await session.execute(
        select(Group, Persona)
        .join(Persona, Persona.group_id == Group.id)
        .where(Group.is_active == True)
        .where(Persona.auto_message_enabled == True)
    )
    return list(result.all())

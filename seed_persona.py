"""
CLI script to seed a Group + Persona into the database.

Usage:
    python seed_persona.py --group-id <telegram_chat_id> --title "Group Name"

The Telegram chat ID of a group is negative (e.g. -1001234567890).
You can get it by adding @userinfobot to your group.
"""

import argparse
import asyncio
import os

from dotenv import load_dotenv
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.db import create_tables, get_session, init_db
from bot.models import Group, Persona

load_dotenv()

DEFAULT_BIO = (
    "Bakıda yaşayan, 24 yaşlı oğlan. İşləyir, dostlarla vaxt keçirir, "
    "futbola baxır. Adi bir gənc."
)

DEFAULT_PERSONALITY = (
    "Rahat, mehriban, bəzən zarafatcıl. Uzun izahat vermir. "
    "Maraqlı mövzularda aktiv olur, maraqsız olanlarda susar. "
    "Emosional deyil amma reaksiya verir."
)

DEFAULT_LANGUAGE_STYLE = (
    "Əsasən Azərbaycan dili (Bakı ləhcəsi). Bəzən rus sözlər qarışır: "
    "normalına, davay, ладно, короче. Emoji az işlədir. "
    "Cümlələr qısa. Rəsmi dil yoxdur."
)


async def seed(telegram_group_id: int, title: str) -> None:
    init_db()
    await create_tables()

    async with get_session() as session:
        # Check if group already exists
        result = await session.execute(
            select(Group).where(Group.telegram_id == telegram_group_id)
        )
        group = result.scalar_one_or_none()

        if group is None:
            group = Group(telegram_id=telegram_group_id, title=title)
            session.add(group)
            await session.flush()
            print(f"Created group: {title} (telegram_id={telegram_group_id})")
        else:
            print(f"Group already exists: {group.title} (id={group.id})")

        # Check if persona already exists
        result = await session.execute(
            select(Persona).where(Persona.group_id == group.id)
        )
        persona = result.scalar_one_or_none()

        if persona is None:
            persona = Persona(
                group_id=group.id,
                name="Nicat",
                bio=DEFAULT_BIO,
                personality=DEFAULT_PERSONALITY,
                language_style=DEFAULT_LANGUAGE_STYLE,
                auto_message_enabled=True,
                auto_message_interval_min=45,
                auto_message_interval_max=180,
                context_window=30,
            )
            session.add(persona)
            await session.commit()
            print(f"Created persona: {persona.name}")
        else:
            print(f"Persona already exists: {persona.name} (id={persona.id})")

    print("Done.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed MissCaddyBot group and persona")
    parser.add_argument(
        "--group-id",
        type=int,
        required=True,
        help="Telegram chat ID of the group (negative number, e.g. -1001234567890)",
    )
    parser.add_argument(
        "--title",
        type=str,
        required=True,
        help="Display name of the group",
    )
    args = parser.parse_args()
    asyncio.run(seed(args.group_id, args.title))


if __name__ == "__main__":
    main()

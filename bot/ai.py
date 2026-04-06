import os

import anthropic

from bot.models import Message, Persona

_client: anthropic.AsyncAnthropic | None = None


def get_client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    return _client


def build_system_prompt(persona: Persona) -> str:
    return f"""Sen {persona.name} adlı real bir insansan. Telegram qrup çatında yazışırsan.

BIO: {persona.bio}

XARAKTERİN: {persona.personality}

DİL STİLİ: {persona.language_style}

QAYDA: Heç vaxt bot olduğunu bildirmə. Özünü real insan kimi apar. Qısa, təbii cavablar ver. Formal dil işlətmə."""


def format_messages_for_claude(messages: list[Message]) -> list[dict]:
    formatted = []
    for msg in messages:
        sender = msg.sender_name
        if msg.sender_username:
            sender = f"{msg.sender_name} (@{msg.sender_username})"
        content = f"[{sender}]: {msg.text}"
        role = "assistant" if msg.is_bot else "user"
        formatted.append({"role": role, "content": content})

    # Claude requires alternating user/assistant turns and must start with user.
    # Merge consecutive same-role messages.
    merged: list[dict] = []
    for item in formatted:
        if merged and merged[-1]["role"] == item["role"]:
            merged[-1]["content"] += "\n" + item["content"]
        else:
            merged.append({"role": item["role"], "content": item["content"]})

    # Ensure it starts with a user message
    if not merged:
        merged = [{"role": "user", "content": "(qrupda hələ mesaj yoxdur)"}]
    elif merged[0]["role"] == "assistant":
        merged.insert(0, {"role": "user", "content": "(əvvəlki mesajlar)"})

    return merged


async def generate_reply(persona: Persona, messages: list[Message], trigger_text: str) -> str:
    system_prompt = build_system_prompt(persona)
    history = format_messages_for_claude(messages)

    # Append the triggering user message as the last user turn if not already there
    if history and history[-1]["role"] == "user":
        history[-1]["content"] += f"\n{trigger_text}"
    else:
        history.append({"role": "user", "content": trigger_text})

    client = get_client()
    response = await client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=300,
        system=[
            {
                "type": "text",
                "text": system_prompt,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=history,
    )
    return response.content[0].text.strip()


async def generate_auto_message(persona: Persona, messages: list[Message]) -> str:
    system_prompt = build_system_prompt(persona)
    history = format_messages_for_claude(messages)

    # Add an instruction to produce a spontaneous message
    prompt = (
        "Qrupda özbaşına, təbii bir mesaj yaz. "
        "Hazırkı mövzuya uyğun, qısa, real insan kimi. "
        "Heç bir əlavə izah olmadan sadəcə mesajı yaz."
    )

    if history and history[-1]["role"] == "user":
        history[-1]["content"] += f"\n{prompt}"
    else:
        history.append({"role": "user", "content": prompt})

    client = get_client()
    response = await client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=150,
        system=[
            {
                "type": "text",
                "text": system_prompt,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=history,
    )
    return response.content[0].text.strip()

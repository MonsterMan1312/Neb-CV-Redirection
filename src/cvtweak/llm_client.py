from __future__ import annotations

import os

from dotenv import load_dotenv
from openai import OpenAI


def default_model() -> str:
    return os.environ.get("OPENAI_MODEL", "gpt-4o-mini")


def get_client() -> OpenAI:
    load_dotenv()
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise SystemExit(
            "OPENAI_API_KEY is not set. Copy .env.example to .env and add your key."
        )
    return OpenAI(api_key=key)


def complete_markdown(
    client: OpenAI,
    *,
    system: str,
    user: str,
    model: str | None = None,
) -> str:
    m = model or default_model()
    resp = client.chat.completions.create(
        model=m,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        temperature=0.4,
    )
    choice = resp.choices[0].message.content
    if not choice:
        raise RuntimeError("Empty response from model")
    return choice.strip()

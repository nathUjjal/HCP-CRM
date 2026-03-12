from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_groq import ChatGroq

TEMPERATURE = 0.2

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

PRIMARY_MODEL = os.getenv("GROQ_PRIMARY_MODEL", "llama-3.1-8b-instant")
FALLBACK_MODEL = os.getenv("GROQ_FALLBACK_MODEL", "llama-3.3-70b-versatile")


def _build_llm(model_name: str) -> ChatGroq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured in backend/.env")
    return ChatGroq(
        groq_api_key=api_key,
        model_name=model_name,
        temperature=TEMPERATURE,
    )


def get_llm() -> ChatGroq:
    primary = _build_llm(PRIMARY_MODEL)
    if FALLBACK_MODEL == PRIMARY_MODEL:
        return primary
    fallback = _build_llm(FALLBACK_MODEL)
    return primary.with_fallbacks([fallback])

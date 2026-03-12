from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

VALID_SENTIMENTS = {"Positive", "Neutral", "Negative"}


def parse_suggestions(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return [str(item) for item in parsed if str(item).strip()]
        except json.JSONDecodeError:
            if value.strip():
                return [value.strip()]
    return []


def validate_sentiment_value(value: str | None) -> str:
    normalized = (value or "Neutral").strip().title()
    if normalized not in VALID_SENTIMENTS:
        return "Neutral"
    return normalized


class InteractionBase(BaseModel):
    hcp_name: str = Field(..., min_length=1, max_length=100)
    interaction_type: str = Field(default="Meeting", max_length=50)
    date: str = Field(default="", max_length=20)
    time: str = Field(default="", max_length=10)
    attendees: str = ""
    topics_discussed: str = ""
    materials_shared: str = ""
    samples_distributed: str = ""
    sentiment: str = "Neutral"
    outcomes: str = ""
    follow_up_actions: str = ""
    ai_suggestions: list[str] = Field(default_factory=list)

    @field_validator("sentiment")
    @classmethod
    def validate_sentiment(cls, value: str) -> str:
        return validate_sentiment_value(value)


class InteractionCreate(InteractionBase):
    pass


class InteractionPut(BaseModel):
    hcp_name: str = Field(..., min_length=1, max_length=100)
    interaction_type: str = Field(default="Meeting", max_length=50)
    date: str = Field(default="", max_length=20)
    time: str = Field(default="", max_length=10)
    attendees: str = ""
    topics_discussed: str = ""
    materials_shared: str = ""
    samples_distributed: str = ""
    sentiment: str = "Neutral"
    outcomes: str = ""
    follow_up_actions: str = ""
    ai_suggestions: list[str] = Field(default_factory=list)

    @field_validator("sentiment")
    @classmethod
    def validate_sentiment(cls, value: str) -> str:
        return validate_sentiment_value(value)


class InteractionPatch(BaseModel):
    hcp_name: str | None = Field(default=None, min_length=1, max_length=100)
    interaction_type: str | None = Field(default=None, max_length=50)
    date: str | None = Field(default=None, max_length=20)
    time: str | None = Field(default=None, max_length=10)
    attendees: str | None = None
    topics_discussed: str | None = None
    materials_shared: str | None = None
    samples_distributed: str | None = None
    sentiment: str | None = None
    outcomes: str | None = None
    follow_up_actions: str | None = None
    ai_suggestions: list[str] | None = None

    @field_validator("sentiment")
    @classmethod
    def validate_sentiment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return validate_sentiment_value(value)


class InteractionResponse(BaseModel):
    id: int
    hcp_name: str
    interaction_type: str
    date: str
    time: str
    attendees: str
    topics_discussed: str
    materials_shared: str
    samples_distributed: str
    sentiment: str
    outcomes: str
    follow_up_actions: str
    ai_suggestions: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AgentChatRequest(BaseModel):
    message: str
    history: list[dict[str, Any]] = Field(default_factory=list)
    interaction_id: int | None = None


class AgentChatResponse(BaseModel):
    reply: str
    action_taken: str
    updated_fields: dict[str, Any] = Field(default_factory=dict)

from __future__ import annotations

import logging

from fastapi import APIRouter

from agent.graph import run_agent
from schemas import AgentChatRequest, AgentChatResponse

router = APIRouter(prefix="/agent", tags=["agent"])
logger = logging.getLogger(__name__)

GENERIC_AGENT_ERROR = (
    "The AI assistant is temporarily unavailable. Please try again in a moment."
)


@router.post("/chat", response_model=AgentChatResponse)
def chat_with_agent(payload: AgentChatRequest) -> AgentChatResponse:
    try:
        result = run_agent(
            message=payload.message,
            history=payload.history,
            interaction_id=payload.interaction_id,
        )
        return AgentChatResponse(**result)
    except Exception as exc:
        logger.exception("Agent chat failed: %s", exc)
        return AgentChatResponse(
            reply=GENERIC_AGENT_ERROR,
            action_taken="error",
            updated_fields={},
        )

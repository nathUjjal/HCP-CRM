from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from typing import Annotated, Any, TypedDict

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode

from agent.llm import get_llm
from agent.tools import (
    edit_interaction,
    edit_interaction_impl,
    get_interaction_payload_impl,
    get_interaction_summary,
    get_interaction_summary_impl,
    log_interaction,
    log_interaction_impl,
    search_hcp_interactions,
    search_hcp_interactions_impl,
    suggest_follow_up_actions,
    suggest_follow_up_actions_impl,
)

SYSTEM_PROMPT = """
You are an AI assistant for a pharmaceutical sales CRM.
You help field reps log and manage their HCP interactions.
You have access to 5 tools: log_interaction, edit_interaction,
get_interaction_summary, suggest_follow_up_actions, search_hcp_interactions.
Always confirm actions taken. Be concise and professional.
For summary, lookup, follow-up suggestion, or update requests about past interactions,
search first when no current interaction ID is available.
If search_hcp_interactions returns matches for a last/latest/recent request, use the first result.
Do not claim that no interactions exist unless search_hcp_interactions returned an empty result set.
""".strip()

TOOLS = [
    log_interaction,
    edit_interaction,
    get_interaction_summary,
    suggest_follow_up_actions,
    search_hcp_interactions,
]

SUMMARY_HINTS = ("summarize", "summary")
FOLLOW_UP_HINTS = ("follow up", "follow-up", "next step", "next steps")
SEARCH_HINTS = (
    "show interactions",
    "show all interactions",
    "find interactions",
    "search interactions",
    "lookup interactions",
    "list interactions",
    "interactions with",
    "interactions about",
)
EDIT_HINTS = ("update", "change", "edit", "modify", "correct", "replace", "add")
WEEKDAY_LOOKUP = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}
DATE_PATTERNS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d")


class AgentState(TypedDict):
    messages: Annotated[list, add_messages]
    interaction_id: int | None
    current_fields: dict[str, Any]
    action_taken: str


def _agent_node(state: AgentState) -> dict[str, list]:
    llm = get_llm().bind_tools(TOOLS)
    response = llm.invoke([SystemMessage(content=SYSTEM_PROMPT), *state["messages"]])
    return {"messages": [response]}


tool_node = ToolNode(TOOLS)


def _should_continue(state: AgentState) -> str:
    last_message = state["messages"][-1]
    if isinstance(last_message, AIMessage) and getattr(last_message, "tool_calls", None):
        return "tools"
    return "end"


builder = StateGraph(AgentState)
builder.add_node("agent_node", _agent_node)
builder.add_node("tools_node", tool_node)
builder.add_edge(START, "agent_node")
builder.add_conditional_edges(
    "agent_node",
    _should_continue,
    {
        "tools": "tools_node",
        "end": END,
    },
)
builder.add_edge("tools_node", "agent_node")
graph = builder.compile()


def _deserialize_tool_content(content: Any) -> Any:
    if isinstance(content, (dict, list)):
        return content
    if isinstance(content, str):
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            stripped = content.strip()
            if stripped.startswith("{") or stripped.startswith("["):
                try:
                    return json.loads(stripped)
                except json.JSONDecodeError:
                    return stripped
            return stripped
    return content


def _coerce_history(history: list[dict[str, Any]]) -> list:
    messages = []
    for item in history:
        role = item.get("role", "user")
        content = str(item.get("content", "")).strip()
        if not content:
            continue
        if role == "assistant":
            messages.append(AIMessage(content=content))
        else:
            messages.append(HumanMessage(content=content))
    return messages


def _extract_action_and_fields(messages: list, interaction_id: int | None) -> tuple[str, dict[str, Any]]:
    last_tool_name = ""
    last_tool_payload: Any = {}

    for message in reversed(messages):
        if isinstance(message, ToolMessage):
            last_tool_payload = _deserialize_tool_content(message.content)
            break

    for message in reversed(messages):
        if isinstance(message, AIMessage) and getattr(message, "tool_calls", None):
            last_tool_name = message.tool_calls[-1]["name"]
            break

    updated_fields: dict[str, Any] = {}
    action_taken = last_tool_name or "responded"

    if last_tool_name == "log_interaction" and isinstance(last_tool_payload, dict):
        updated_fields = dict(last_tool_payload.get("extracted_data", {}))
        if last_tool_payload.get("interaction_id") is not None:
            updated_fields["id"] = last_tool_payload["interaction_id"]
    elif last_tool_name == "edit_interaction" and isinstance(last_tool_payload, dict):
        if "error" in last_tool_payload:
            updated_fields = {}
        else:
            updated_fields = dict(last_tool_payload.get("updated_fields", {}))
            if last_tool_payload.get("interaction_id") is not None:
                updated_fields["id"] = last_tool_payload["interaction_id"]
    elif last_tool_name == "suggest_follow_up_actions":
        suggestions = (
            last_tool_payload
            if isinstance(last_tool_payload, list)
            else last_tool_payload.get("suggestions", [])
            if isinstance(last_tool_payload, dict)
            else []
        )
        if suggestions:
            updated_fields = {"ai_suggestions": suggestions}
            if interaction_id is not None:
                updated_fields["id"] = interaction_id

    return action_taken, updated_fields


def _normalize_intent_text(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", " ", value.lower())
    return re.sub(r"\s+", " ", normalized).strip()


def _looks_like_contextual_edit(text: str) -> bool:
    past_reference = any(
        phrase in text
        for phrase in ("last call", "last meeting", "previous call", "previous meeting", "yesterday")
    )
    update_signal = any(
        phrase in text
        for phrase in (
            "mentioned",
            "mentions",
            "wants",
            "requested",
            "needs",
            "asked for",
            "agreed",
            "samples",
            "sample",
        )
    )
    return past_reference and update_signal


def _is_edit_request(text: str) -> bool:
    return any(hint in text for hint in EDIT_HINTS) or _looks_like_contextual_edit(text)


def _is_summary_request(text: str) -> bool:
    return any(hint in text for hint in SUMMARY_HINTS)


def _looks_like_new_interaction(message: str, text: str) -> bool:
    if _is_edit_request(text) or _is_summary_request(text) or _is_search_request(text):
        return False

    lead_hints = (
        "met ",
        "i met ",
        "called ",
        "i called ",
        "email sent ",
        "emailed ",
        "had a conference",
        "had a meeting",
        "quick call",
        "spoke with ",
        "visited ",
    )
    cue_hints = (
        "today",
        "this morning",
        "this afternoon",
        "meeting",
        "call",
        "email",
        "conference",
        "discussed",
        "shared",
        "sentiment",
        "brochure",
        "follow up in",
        "follow-up in",
    )
    return text.startswith(lead_hints) or (any(hint in text for hint in cue_hints) and ("." in message or "\n" in message))


def _is_follow_up_request(message: str, text: str) -> bool:
    if _is_edit_request(text) or _looks_like_new_interaction(message, text):
        return False

    request_hints = (
        "what follow up",
        "what follow-up",
        "what should i do",
        "suggest next step",
        "suggest next steps",
        "suggest follow up",
        "suggest follow-up",
        "recommend follow up",
        "recommend follow-up",
        "next steps",
    )
    message_lower = message.lower().strip()
    return any(hint in text for hint in request_hints) or message_lower.endswith("?") and any(
        hint in text for hint in FOLLOW_UP_HINTS
    )


def _is_search_request(text: str) -> bool:
    if any(hint in text for hint in SEARCH_HINTS):
        return True
    return text.startswith(("show ", "find ", "search ", "lookup ", "list ")) and "interaction" in text


def _format_search_results(results: list[dict[str, Any]]) -> str:
    lines = []
    for item in results[:5]:
        topic = str(item.get("topics_discussed") or "No topic recorded").strip()
        lines.append(
            f"- {item.get('hcp_name', 'Unknown HCP')} on {item.get('date') or 'unknown date'} "
            f"at {item.get('time') or 'unknown time'} ({item.get('sentiment') or 'Neutral'}): {topic}"
        )
    return "Matching interactions:\n" + "\n".join(lines)


def _resolve_interaction_id(message: str, interaction_id: int | None) -> tuple[int | None, list[dict[str, Any]]]:
    if interaction_id is not None:
        return interaction_id, []

    search_payload = search_hcp_interactions_impl(message)
    results = search_payload.get("results", []) if isinstance(search_payload, dict) else []
    if not results:
        return None, []
    return int(results[0]["id"]), results


def _next_weekday(reference: date, weekday: int) -> date:
    days_ahead = (weekday - reference.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return reference + timedelta(days=days_ahead)


def _this_weekday(reference: date, weekday: int) -> date:
    days_delta = weekday - reference.weekday()
    return reference + timedelta(days=days_delta)


def _last_weekday(reference: date, weekday: int) -> date:
    days_back = (reference.weekday() - weekday) % 7
    if days_back == 0:
        days_back = 7
    return reference - timedelta(days=days_back)


def _parse_date_phrase(value: str) -> str | None:
    phrase = value.strip().lower().strip(" .")
    if not phrase:
        return None

    for pattern in DATE_PATTERNS:
        try:
            return datetime.strptime(phrase, pattern).date().isoformat()
        except ValueError:
            continue

    today = datetime.now().date()
    if phrase == "today":
        return today.isoformat()
    if phrase == "tomorrow":
        return (today + timedelta(days=1)).isoformat()
    if phrase == "yesterday":
        return (today - timedelta(days=1)).isoformat()

    weekday_match = re.fullmatch(r"(next|this|last)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)", phrase)
    if weekday_match:
        qualifier, weekday_name = weekday_match.groups()
        weekday = WEEKDAY_LOOKUP[weekday_name]
        if qualifier == "next":
            return _next_weekday(today, weekday).isoformat()
        if qualifier == "this":
            return _this_weekday(today, weekday).isoformat()
        return _last_weekday(today, weekday).isoformat()

    if phrase in WEEKDAY_LOOKUP:
        return _next_weekday(today, WEEKDAY_LOOKUP[phrase]).isoformat()

    return None


def _replace_relative_dates(text: str) -> str:
    updated = text
    replacements = {
        "today": _parse_date_phrase("today"),
        "tomorrow": _parse_date_phrase("tomorrow"),
        "yesterday": _parse_date_phrase("yesterday"),
    }

    for label, resolved in replacements.items():
        if not resolved:
            continue
        updated = re.sub(
            rf"\b{label}\b",
            lambda match: f"{match.group(0)} ({resolved})",
            updated,
            flags=re.IGNORECASE,
        )

    weekday_pattern = re.compile(
        r"\b(next|this|last)\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
        re.IGNORECASE,
    )

    def _weekday_replacer(match: re.Match[str]) -> str:
        phrase = match.group(0)
        resolved = _parse_date_phrase(phrase)
        if not resolved:
            return phrase
        return f"{phrase} ({resolved})"

    return weekday_pattern.sub(_weekday_replacer, updated)


def _extract_sentiment_update(message: str) -> str | None:
    normalized = _normalize_intent_text(message)
    direct_match = re.search(r"\bsentiment\s+(?:to|as)\s+(positive|neutral|negative)\b", normalized)
    if direct_match:
        return direct_match.group(1).title()

    generic_match = re.search(
        r"\b(?:mark|set|change|update)\b.*\b(positive|neutral|negative)\b",
        normalized,
    )
    if generic_match:
        return generic_match.group(1).title()

    return None


def _extract_date_update(message: str) -> str | None:
    match = re.search(
        r"\bdate\s+(?:to|as)\s+(?P<value>[^,.]+?)(?:\s+and\s+|$)",
        message,
        flags=re.IGNORECASE,
    )
    if not match:
        return None
    return _parse_date_phrase(match.group("value"))


def _extract_topics_update(message: str) -> str | None:
    patterns = [
        r"\b(?:change|update|set|edit|modify)\s+(?:the\s+)?topics?\s+(?:discussed\s+)?to\s+(?P<text>.+?)(?:\s+and\s+(?:add|set|change|update|edit|modify)\b|$)",
        r"\btopics?\s+(?:discussed\s+)?(?:to|as)\s+(?P<text>.+?)(?:\s+and\s+(?:add|set|change|update|edit|modify)\b|$)",
    ]
    for pattern in patterns:
        match = re.search(pattern, message, flags=re.IGNORECASE)
        if match:
            candidate = match.group("text").strip().strip(" .")
            if candidate:
                return candidate
    return None


def _normalize_action_sentence(value: str) -> str:
    cleaned = value.strip().strip(" .")
    cleaned = re.sub(r"^(?:that|to)\s+", "", cleaned, flags=re.IGNORECASE)
    cleaned = _replace_relative_dates(cleaned)
    cleaned = cleaned[:1].upper() + cleaned[1:] if cleaned else cleaned
    if cleaned and cleaned[-1] not in ".!?":
        cleaned += "."
    return cleaned


def _extract_follow_up_action(message: str) -> str | None:
    patterns = [
        r"\badd\s+follow[ -]?up\s+actions?\s*[:\-]?\s*(?P<text>.+)$",
        r"\badd\s+follow[ -]?up\s+action\s*[:\-]?\s*(?P<text>.+)$",
        r"\bfollow[ -]?up\s+actions?\s*(?:to|as|:)?\s*(?P<text>.+)$",
        r"\badd(?:\s+that)?\s+(?P<text>.+)$",
        r"\binclude(?:\s+that)?\s+(?P<text>.+)$",
    ]
    for pattern in patterns:
        match = re.search(pattern, message, flags=re.IGNORECASE)
        if match:
            candidate = match.group("text").strip()
            if candidate:
                return _normalize_action_sentence(candidate)
    return None


def _extract_samples_update(message: str) -> str | None:
    patterns = [
        r"\b(?:wants|needs|requested|asked\s+for)\s+(?P<count>\d+)\s+(?P<modifier>more\s+)?samples?\b",
        r"\b(?P<count>\d+)\s+(?P<modifier>more\s+)?samples?\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, message, flags=re.IGNORECASE)
        if match:
            count = match.group("count")
            modifier = (match.groupdict().get("modifier") or "").strip().lower()
            qualifier = " more" if modifier else ""
            return f"{count}{qualifier} samples requested."
    return None


def _merge_multiline_notes(existing: str, new_note: str) -> str:
    existing = (existing or "").strip()
    if not existing:
        return new_note

    normalized_existing = _normalize_intent_text(existing)
    normalized_new = _normalize_intent_text(new_note)
    if normalized_new and normalized_new in normalized_existing:
        return existing

    return f"{existing}\n{new_note}"


def _merge_follow_up_actions(existing: str, new_action: str) -> str:
    return _merge_multiline_notes(existing, new_action)


def _looks_like_raw_tool_reply(value: str) -> bool:
    stripped = value.strip().lower()
    if not stripped:
        return False
    return stripped.startswith("<edit_interaction>") or stripped.startswith("<suggest_follow_up_actions>") or stripped.startswith("<get_interaction_summary>") or stripped.endswith("</function>")


def _handle_edit_request(message: str, interaction_id: int | None) -> dict[str, Any] | None:
    normalized_message = _normalize_intent_text(message)
    if not _is_edit_request(normalized_message):
        return None

    resolved_id, _ = _resolve_interaction_id(message, interaction_id)
    if resolved_id is None:
        return {
            "reply": "I couldn't find a logged interaction to update.",
            "action_taken": "search_hcp_interactions",
            "updated_fields": {},
        }

    existing_interaction = get_interaction_payload_impl(resolved_id)
    if existing_interaction is None:
        return {
            "reply": "I couldn't find a logged interaction to update.",
            "action_taken": "search_hcp_interactions",
            "updated_fields": {},
        }

    updates: dict[str, Any] = {}

    sentiment = _extract_sentiment_update(message)
    if sentiment:
        updates["sentiment"] = sentiment

    explicit_date = _extract_date_update(message)
    if explicit_date:
        updates["date"] = explicit_date

    topics_update = _extract_topics_update(message)
    if topics_update:
        updates["topics_discussed"] = topics_update

    samples_update = _extract_samples_update(message)
    if samples_update:
        updates["samples_distributed"] = _merge_multiline_notes(
            str(existing_interaction.get("samples_distributed") or ""),
            samples_update,
        )

    follow_up_action = _extract_follow_up_action(message)
    if follow_up_action:
        updates["follow_up_actions"] = _merge_follow_up_actions(
            str(existing_interaction.get("follow_up_actions") or ""),
            follow_up_action,
        )

    if not updates:
        return None

    result = edit_interaction_impl(resolved_id, updates)
    if isinstance(result, dict) and result.get("error"):
        return {
            "reply": "I couldn't update that interaction.",
            "action_taken": "edit_interaction",
            "updated_fields": {},
        }

    updated_fields = dict(result.get("updated_fields", {}))
    updated_fields["id"] = resolved_id

    updated_labels = []
    if "sentiment" in updated_fields:
        updated_labels.append("sentiment")
    if "date" in updated_fields:
        updated_labels.append("date")
    if "topics_discussed" in updated_fields:
        updated_labels.append("topics discussed")
    if "samples_distributed" in updated_fields:
        updated_labels.append("samples distributed")
    if "follow_up_actions" in updated_fields:
        updated_labels.append("follow-up actions")

    reply = "The interaction has been updated."
    if updated_labels:
        reply = "The interaction has been updated with the new " + ", ".join(updated_labels) + "."

    return {
        "reply": reply,
        "action_taken": "edit_interaction",
        "updated_fields": updated_fields,
    }


def _handle_direct_request(message: str, interaction_id: int | None) -> dict[str, Any] | None:
    edit_response = _handle_edit_request(message, interaction_id)
    if edit_response is not None:
        return edit_response

    normalized_message = _normalize_intent_text(message)

    if _looks_like_new_interaction(message, normalized_message):
        result = log_interaction_impl(message)
        updated_fields = dict(result.get("extracted_data", {}))
        reply = f"Logged a new interaction with {updated_fields.get('hcp_name', 'the HCP')}."
        return {
            "reply": reply,
            "action_taken": "log_interaction",
            "updated_fields": updated_fields,
        }

    if _is_summary_request(normalized_message):
        resolved_id, _ = _resolve_interaction_id(message, interaction_id)
        if resolved_id is None:
            return {
                "reply": "I couldn't find a logged interaction matching that request.",
                "action_taken": "search_hcp_interactions",
                "updated_fields": {},
            }
        return {
            "reply": get_interaction_summary_impl(resolved_id),
            "action_taken": "get_interaction_summary",
            "updated_fields": {},
        }

    if _is_follow_up_request(message, normalized_message):
        resolved_id, _ = _resolve_interaction_id(message, interaction_id)
        if resolved_id is None:
            return {
                "reply": "I couldn't find a logged interaction matching that request.",
                "action_taken": "search_hcp_interactions",
                "updated_fields": {},
            }

        suggestions = suggest_follow_up_actions_impl(resolved_id)
        if isinstance(suggestions, dict) and suggestions.get("error"):
            return {
                "reply": "I couldn't generate follow-up actions for that interaction.",
                "action_taken": "suggest_follow_up_actions",
                "updated_fields": {},
            }

        reply = "Recommended follow-up actions:\n" + "\n".join(
            f"{index}. {item}" for index, item in enumerate(suggestions, start=1)
        )
        return {
            "reply": reply,
            "action_taken": "suggest_follow_up_actions",
            "updated_fields": {"ai_suggestions": suggestions},
        }

    if _is_search_request(normalized_message):
        search_payload = search_hcp_interactions_impl(message)
        results = search_payload.get("results", []) if isinstance(search_payload, dict) else []
        if not results:
            return {
                "reply": "I couldn't find any logged interactions matching that request.",
                "action_taken": "search_hcp_interactions",
                "updated_fields": {},
            }
        return {
            "reply": _format_search_results(results),
            "action_taken": "search_hcp_interactions",
            "updated_fields": {},
        }

    return None


def run_agent(message: str, history: list[dict[str, Any]], interaction_id: int | None) -> dict[str, Any]:
    direct_response = _handle_direct_request(message, interaction_id)
    if direct_response is not None:
        return direct_response

    history_messages = _coerce_history(history)
    current_message = message.strip()
    if interaction_id is not None:
        current_message = f"{current_message}\n\nCurrent interaction ID: {interaction_id}"

    final_state = graph.invoke(
        {
            "messages": [*history_messages, HumanMessage(content=current_message)],
            "interaction_id": interaction_id,
            "current_fields": {},
            "action_taken": "",
        }
    )

    messages = final_state["messages"]
    reply = ""
    for item in reversed(messages):
        if isinstance(item, AIMessage) and not getattr(item, "tool_calls", None):
            reply = str(item.content).strip()
            break

    action_taken, updated_fields = _extract_action_and_fields(messages, interaction_id)
    if _looks_like_raw_tool_reply(reply):
        reply = "I couldn't complete that update cleanly. Please load the interaction from history and try the edit again."
    return {
        "reply": reply,
        "action_taken": action_taken,
        "updated_fields": updated_fields,
    }





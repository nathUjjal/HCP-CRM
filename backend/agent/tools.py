from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any

from langchain_core.tools import tool

from agent.llm import get_llm
from database import SessionLocal
from models import Interaction
from schemas import parse_suggestions, validate_sentiment_value

ALLOWED_FIELDS = {
    "hcp_name",
    "interaction_type",
    "date",
    "time",
    "attendees",
    "topics_discussed",
    "materials_shared",
    "samples_distributed",
    "sentiment",
    "outcomes",
    "follow_up_actions",
    "ai_suggestions",
}

HONORIFICS = {"dr", "doctor", "mr", "mrs", "ms", "miss", "prof", "professor"}
SEARCH_STOPWORDS = {
    "a",
    "about",
    "actions",
    "all",
    "an",
    "and",
    "any",
    "details",
    "find",
    "follow",
    "for",
    "give",
    "interaction",
    "interactions",
    "last",
    "latest",
    "list",
    "lookup",
    "me",
    "my",
    "of",
    "on",
    "recent",
    "search",
    "show",
    "step",
    "steps",
    "summarize",
    "summary",
    "take",
    "the",
    "up",
    "what",
    "with",
}
DATE_FORMATS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d")
TIME_FORMATS = ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p")


def _safe_json_extract(content: str, fallback: Any) -> Any:
    content = (content or "").strip()
    if not content:
        return fallback

    for candidate in (content,):
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    object_match = re.search(r"\{.*\}", content, re.DOTALL)
    if object_match:
        try:
            return json.loads(object_match.group(0))
        except json.JSONDecodeError:
            pass

    list_match = re.search(r"\[.*\]", content, re.DOTALL)
    if list_match:
        try:
            return json.loads(list_match.group(0))
        except json.JSONDecodeError:
            pass

    return fallback


def _invoke_text(prompt: str) -> str:
    return str(get_llm().invoke(prompt).content).strip()


def _normalize_search_text(value: str | None) -> str:
    normalized = re.sub(r"[^a-z0-9]+", " ", (value or "").lower())
    return re.sub(r"\s+", " ", normalized).strip()


def _tokenize_search_text(value: str | None) -> list[str]:
    tokens = []
    for token in _normalize_search_text(value).split():
        if len(token) < 2:
            continue
        if token in HONORIFICS or token in SEARCH_STOPWORDS:
            continue
        tokens.append(token)
    return tokens


def _parse_interaction_timestamp(date_value: str | None, time_value: str | None) -> datetime:
    parsed_date = None
    for date_format in DATE_FORMATS:
        try:
            parsed_date = datetime.strptime((date_value or "").strip(), date_format).date()
            break
        except ValueError:
            continue

    parsed_time = None
    for time_format in TIME_FORMATS:
        try:
            parsed_time = datetime.strptime((time_value or "").strip(), time_format).time()
            break
        except ValueError:
            continue

    if parsed_date and parsed_time:
        return datetime.combine(parsed_date, parsed_time)
    if parsed_date:
        return datetime.combine(parsed_date, datetime.min.time())
    return datetime.min


def _interaction_match_score(interaction: Interaction, query: str, query_tokens: list[str]) -> int:
    normalized_query = _normalize_search_text(query)
    name = _normalize_search_text(interaction.hcp_name)
    topics = _normalize_search_text(interaction.topics_discussed)
    attendees = _normalize_search_text(interaction.attendees)
    materials = _normalize_search_text(interaction.materials_shared)
    samples = _normalize_search_text(interaction.samples_distributed)
    outcomes = _normalize_search_text(interaction.outcomes)
    follow_up = _normalize_search_text(interaction.follow_up_actions)

    primary_text = " ".join(part for part in [name, topics] if part)
    full_text = " ".join(
        part
        for part in [name, topics, attendees, materials, samples, outcomes, follow_up]
        if part
    )

    score = 0
    if normalized_query:
        if normalized_query == name:
            score += 160
        elif normalized_query in name:
            score += 120
        elif normalized_query in primary_text:
            score += 90
        elif normalized_query in full_text:
            score += 70

    if not query_tokens:
        return score

    query_token_set = set(query_tokens)
    name_tokens = set(_tokenize_search_text(interaction.hcp_name))
    topic_tokens = set(_tokenize_search_text(interaction.topics_discussed))
    all_tokens = set(_tokenize_search_text(full_text))

    overlap_name = query_token_set & name_tokens
    overlap_topics = query_token_set & topic_tokens
    overlap_all = query_token_set & all_tokens

    score += len(overlap_name) * 55
    score += len(overlap_topics) * 25
    score += max(len(overlap_all) - len(overlap_topics), 0) * 10

    if overlap_name == query_token_set:
        score += 40
    elif overlap_topics == query_token_set:
        score += 20

    if len(query_token_set) == 1 and overlap_name:
        score += 25

    return score


def _interaction_to_payload(interaction: Interaction) -> dict[str, Any]:
    return {
        "id": interaction.id,
        "hcp_name": interaction.hcp_name,
        "interaction_type": interaction.interaction_type,
        "date": interaction.date or "",
        "time": interaction.time or "",
        "attendees": interaction.attendees or "",
        "topics_discussed": interaction.topics_discussed or "",
        "materials_shared": interaction.materials_shared or "",
        "samples_distributed": interaction.samples_distributed or "",
        "sentiment": interaction.sentiment or "Neutral",
        "outcomes": interaction.outcomes or "",
        "follow_up_actions": interaction.follow_up_actions or "",
        "ai_suggestions": parse_suggestions(interaction.ai_suggestions),
    }


def get_interaction_payload_impl(interaction_id: int) -> dict[str, Any] | None:
    with SessionLocal() as db:
        interaction = db.get(Interaction, interaction_id)
        if not interaction:
            return None
        return _interaction_to_payload(interaction)


def get_interaction_summary_impl(interaction_id: int) -> str:
    with SessionLocal() as db:
        interaction = db.get(Interaction, interaction_id)
        if not interaction:
            return "Interaction not found."

        prompt = f"""
Summarize this HCP interaction in 3 sentences for a field sales rep.

Interaction data:
{json.dumps(_interaction_to_payload(interaction), indent=2)}
""".strip()
        return _invoke_text(prompt)


def suggest_follow_up_actions_impl(interaction_id: int) -> list[str] | dict[str, Any]:
    with SessionLocal() as db:
        interaction = db.get(Interaction, interaction_id)
        if not interaction:
            return {"error": "Interaction not found"}

        prompt = f"""
You are a life sciences sales coach. Based on this HCP interaction, suggest 3 specific follow-up
actions the sales rep should take within the next 2 weeks. Format as a JSON list of strings.

Topics discussed: {interaction.topics_discussed}
Sentiment: {interaction.sentiment}
Outcomes: {interaction.outcomes}
Follow-up actions already noted: {interaction.follow_up_actions}
""".strip()

        suggestions = _safe_json_extract(_invoke_text(prompt), [])
        if not isinstance(suggestions, list):
            suggestions = parse_suggestions(suggestions)
        suggestions = [str(item).strip() for item in suggestions if str(item).strip()][:3]

        interaction.ai_suggestions = json.dumps(suggestions)
        interaction.updated_at = datetime.utcnow()
        db.commit()

        return suggestions


def search_hcp_interactions_impl(query: str) -> dict[str, Any]:
    normalized_query = _normalize_search_text(query)
    query_tokens = _tokenize_search_text(query)

    with SessionLocal() as db:
        matches = []
        for item in db.query(Interaction).all():
            score = _interaction_match_score(item, normalized_query, query_tokens)
            if score <= 0:
                continue
            matches.append((score, _parse_interaction_timestamp(item.date, item.time), item))

        matches.sort(
            key=lambda entry: (
                entry[0],
                entry[1],
                entry[2].updated_at or entry[2].created_at or datetime.min,
            ),
            reverse=True,
        )

        if not matches:
            return {"results": [], "message": "No matching interactions found"}

        results = [
            {
                "id": item.id,
                "hcp_name": item.hcp_name,
                "date": item.date,
                "time": item.time,
                "sentiment": item.sentiment,
                "topics_discussed": (item.topics_discussed or "")[:120],
            }
            for _, _, item in matches[:10]
        ]
        return {"results": results}


def edit_interaction_impl(interaction_id: int, fields_to_update: dict[str, Any]) -> dict[str, Any]:
    allowed_updates = {
        key: value
        for key, value in (fields_to_update or {}).items()
        if key in ALLOWED_FIELDS
    }
    if "sentiment" in allowed_updates:
        allowed_updates["sentiment"] = validate_sentiment_value(allowed_updates["sentiment"])

    with SessionLocal() as db:
        interaction = db.get(Interaction, interaction_id)
        if not interaction:
            return {"error": "Interaction not found"}

        for key, value in allowed_updates.items():
            if key == "ai_suggestions":
                setattr(interaction, key, json.dumps(value or []))
            else:
                setattr(interaction, key, value)
        interaction.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(interaction)

        return {
            "status": "updated",
            "interaction_id": interaction.id,
            "updated_fields": allowed_updates,
            "interaction": _interaction_to_payload(interaction),
        }


def log_interaction_impl(raw_text: str) -> dict[str, Any]:
    now = datetime.now()
    prompt = f"""
You extract structured CRM data from field sales interaction notes.
Current date: {now.strftime("%Y-%m-%d")}
Current time: {now.strftime("%H:%M")}

Return valid JSON with exactly these keys:
hcp_name, interaction_type, date, time, attendees, topics_discussed, materials_shared,
samples_distributed, sentiment, outcomes, follow_up_actions.

Rules:
- sentiment must be one of Positive, Neutral, Negative.
- If the note says today, use {now.strftime("%Y-%m-%d")}.
- If time is missing, use {now.strftime("%H:%M")}.
- Keep missing text fields as empty strings.
- interaction_type must be one of Meeting, Call, Email, Conference, Other.

Interaction note:
{raw_text}
""".strip()
    extracted = _safe_json_extract(
        _invoke_text(prompt),
        {
            "hcp_name": "",
            "interaction_type": "Meeting",
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M"),
            "attendees": "",
            "topics_discussed": raw_text,
            "materials_shared": "",
            "samples_distributed": "",
            "sentiment": "Neutral",
            "outcomes": "",
            "follow_up_actions": "",
        },
    )

    cleaned = {
        "hcp_name": str(extracted.get("hcp_name") or "Unknown HCP").strip(),
        "interaction_type": str(extracted.get("interaction_type") or "Meeting").strip().title(),
        "date": str(extracted.get("date") or now.strftime("%Y-%m-%d")).strip(),
        "time": str(extracted.get("time") or now.strftime("%H:%M")).strip(),
        "attendees": str(extracted.get("attendees") or "").strip(),
        "topics_discussed": str(extracted.get("topics_discussed") or raw_text).strip(),
        "materials_shared": str(extracted.get("materials_shared") or "").strip(),
        "samples_distributed": str(extracted.get("samples_distributed") or "").strip(),
        "sentiment": validate_sentiment_value(str(extracted.get("sentiment") or "Neutral")),
        "outcomes": str(extracted.get("outcomes") or "").strip(),
        "follow_up_actions": str(extracted.get("follow_up_actions") or "").strip(),
    }

    if cleaned["interaction_type"] not in {"Meeting", "Call", "Email", "Conference", "Other"}:
        cleaned["interaction_type"] = "Meeting"

    with SessionLocal() as db:
        interaction = Interaction(**cleaned, ai_suggestions="[]")
        db.add(interaction)
        db.commit()
        db.refresh(interaction)
        return {
            "status": "logged",
            "interaction_id": interaction.id,
            "extracted_data": _interaction_to_payload(interaction),
        }


@tool
def log_interaction(raw_text: str) -> dict[str, Any]:
    """Extracts structured interaction data from a natural language summary and saves it to the database."""
    return log_interaction_impl(raw_text)


@tool
def edit_interaction(interaction_id: int, fields_to_update: dict[str, Any]) -> dict[str, Any]:
    """Modifies one or more fields of an existing logged interaction identified by its ID."""
    return edit_interaction_impl(interaction_id, fields_to_update)


@tool
def get_interaction_summary(interaction_id: int) -> str:
    """Retrieves a specific interaction and returns an AI-generated natural language summary of it."""
    return get_interaction_summary_impl(interaction_id)


@tool
def suggest_follow_up_actions(interaction_id: int) -> list[str] | dict[str, Any]:
    """Analyses a logged interaction and suggests intelligent follow-up actions for the sales rep."""
    return suggest_follow_up_actions_impl(interaction_id)


@tool
def search_hcp_interactions(query: str) -> dict[str, Any]:
    """Searches past interactions by HCP name or topic keyword and returns a summary list."""
    return search_hcp_interactions_impl(query)


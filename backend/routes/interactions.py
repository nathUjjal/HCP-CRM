from __future__ import annotations

import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import Interaction
from schemas import (
    InteractionCreate,
    InteractionPatch,
    InteractionPut,
    InteractionResponse,
    parse_suggestions,
)

router = APIRouter(prefix="/interactions", tags=["interactions"])


def serialize_interaction(interaction: Interaction) -> InteractionResponse:
    return InteractionResponse(
        id=interaction.id,
        hcp_name=interaction.hcp_name,
        interaction_type=interaction.interaction_type,
        date=interaction.date or "",
        time=interaction.time or "",
        attendees=interaction.attendees or "",
        topics_discussed=interaction.topics_discussed or "",
        materials_shared=interaction.materials_shared or "",
        samples_distributed=interaction.samples_distributed or "",
        sentiment=interaction.sentiment or "Neutral",
        outcomes=interaction.outcomes or "",
        follow_up_actions=interaction.follow_up_actions or "",
        ai_suggestions=parse_suggestions(interaction.ai_suggestions),
        created_at=interaction.created_at,
        updated_at=interaction.updated_at,
    )


def apply_updates(interaction: Interaction, updates: dict) -> Interaction:
    for key, value in updates.items():
        if key == "ai_suggestions":
            setattr(interaction, key, json.dumps(value or []))
        elif value is not None:
            setattr(interaction, key, value)
    interaction.updated_at = datetime.utcnow()
    return interaction


@router.post("/", response_model=InteractionResponse, status_code=status.HTTP_201_CREATED)
def create_interaction(payload: InteractionCreate, db: Session = Depends(get_db)) -> InteractionResponse:
    interaction = Interaction(
        hcp_name=payload.hcp_name,
        interaction_type=payload.interaction_type,
        date=payload.date,
        time=payload.time,
        attendees=payload.attendees,
        topics_discussed=payload.topics_discussed,
        materials_shared=payload.materials_shared,
        samples_distributed=payload.samples_distributed,
        sentiment=payload.sentiment,
        outcomes=payload.outcomes,
        follow_up_actions=payload.follow_up_actions,
        ai_suggestions=json.dumps(payload.ai_suggestions),
    )
    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return serialize_interaction(interaction)


@router.get("/", response_model=list[InteractionResponse])
def list_interactions(
    hcp_name: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[InteractionResponse]:
    query = db.query(Interaction).order_by(Interaction.updated_at.desc())
    if hcp_name:
        query = query.filter(Interaction.hcp_name.ilike(f"%{hcp_name}%"))
    return [serialize_interaction(item) for item in query.all()]


@router.get("/{interaction_id}", response_model=InteractionResponse)
def get_interaction(interaction_id: int, db: Session = Depends(get_db)) -> InteractionResponse:
    interaction = db.get(Interaction, interaction_id)
    if not interaction:
        raise HTTPException(status_code=404, detail="Interaction not found")
    return serialize_interaction(interaction)


@router.put("/{interaction_id}", response_model=InteractionResponse)
def replace_interaction(
    interaction_id: int,
    payload: InteractionPut,
    db: Session = Depends(get_db),
) -> InteractionResponse:
    interaction = db.get(Interaction, interaction_id)
    if not interaction:
        raise HTTPException(status_code=404, detail="Interaction not found")
    apply_updates(interaction, payload.model_dump())
    db.commit()
    db.refresh(interaction)
    return serialize_interaction(interaction)


@router.patch("/{interaction_id}", response_model=InteractionResponse)
def update_interaction(
    interaction_id: int,
    payload: InteractionPatch,
    db: Session = Depends(get_db),
) -> InteractionResponse:
    interaction = db.get(Interaction, interaction_id)
    if not interaction:
        raise HTTPException(status_code=404, detail="Interaction not found")
    updates = payload.model_dump(exclude_unset=True)
    apply_updates(interaction, updates)
    db.commit()
    db.refresh(interaction)
    return serialize_interaction(interaction)


@router.delete("/{interaction_id}")
def delete_interaction(interaction_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    interaction = db.get(Interaction, interaction_id)
    if not interaction:
        raise HTTPException(status_code=404, detail="Interaction not found")
    db.delete(interaction)
    db.commit()
    return {"status": "deleted"}

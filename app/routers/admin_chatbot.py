from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Chatbot
from app.dependencies.auth import get_current_company

router = APIRouter(prefix="/admin/chatbots", tags=["Admin Chatbots"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------
# GET /admin/chatbots
# ---------------------------
@router.get("")
def list_chatbots(
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    return (
        db.query(Chatbot)
        .filter(Chatbot.company_id == company_id)
        .all()
    )


# ---------------------------
# POST /admin/chatbots
# ---------------------------
@router.post("")
def create_chatbot(
    payload: dict,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    chatbot = Chatbot(
        company_id=company_id,
        name=payload.get("name", "NexAssist"),
        theme_color=payload.get("theme_color", "#2563eb"),
        ui_variant=payload.get("ui_variant", "compact"),
        icon=payload.get("icon", "default"),
        tone=payload.get("tone", "professional"),
        welcome_message=payload.get("welcome_message", "Hi! How can I help you?"),
        custom_rules=payload.get("custom_rules", "")
    )

    db.add(chatbot)
    db.commit()
    db.refresh(chatbot)
    return chatbot


# ---------------------------
# PUT /admin/chatbots/{id}
# ---------------------------
@router.put("/{chatbot_id}")
def update_chatbot(
    chatbot_id: int,
    payload: dict,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    chatbot = (
        db.query(Chatbot)
        .filter(
            Chatbot.id == chatbot_id,
            Chatbot.company_id == company_id
        )
        .first()
    )

    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    for field in [
        "name",
        "theme_color",
        "ui_variant",
        "icon",
        "tone",
        "welcome_message",
        "custom_rules"
    ]:
        if field in payload:
            setattr(chatbot, field, payload[field])

    db.commit()
    return chatbot


# ---------------------------
# DELETE /admin/chatbots/{id}
# ---------------------------
@router.delete("/{chatbot_id}")
def delete_chatbot(
    chatbot_id: int,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    chatbot = (
        db.query(Chatbot)
        .filter(
            Chatbot.id == chatbot_id,
            Chatbot.company_id == company_id
        )
        .first()
    )

    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    db.delete(chatbot)
    db.commit()

    return {"status": "deleted"}

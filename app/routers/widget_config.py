from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.dependencies.widget import get_widget_context
from app.models import Chatbot

router = APIRouter(prefix="/widget/config", tags=["Widget"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("")
def get_chatbot_config(
    ctx = Depends(get_widget_context),
    db: Session = Depends(get_db)
):
    chatbot = (
        db.query(Chatbot)
        .filter(Chatbot.id == ctx["chatbot_id"])
        .first()
    )

    return {
        "name": chatbot.name,
        "primary_color": chatbot.theme_color,
        "icon": chatbot.icon,
        "ui_variant": chatbot.ui_variant,
        "welcome_message": chatbot.welcome_message,
    }

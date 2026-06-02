from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.dependencies.database import get_db
from app.dependencies.widget import get_widget_context
from app.models import Chatbot

router = APIRouter(prefix="/widget/config", tags=["Widget"])

@router.get("")
def get_chatbot_config(
    ctx: dict = Depends(get_widget_context),
):
    chatbot = ctx["chatbot"]

    return {
        "name": chatbot.name,
        "primary_color": chatbot.theme_color,
        "icon": chatbot.icon,
        "ui_variant": chatbot.ui_variant,
        "welcome_message": chatbot.welcome_message,
        "tone": chatbot.tone,
        "faqs": [{"question": faq.question, "answer": faq.answer} for faq in chatbot.faqs]
    }

import json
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

    # Parse lead form fields from JSON string
    try:
        lead_fields = json.loads(chatbot.lead_form_fields or '[]')
    except (json.JSONDecodeError, TypeError):
        lead_fields = []

    return {
        "name": chatbot.name,
        "primary_color": chatbot.theme_color,
        "secondary_color": chatbot.secondary_color or "#8f5cf6",
        "theme_mode": chatbot.theme_mode or "light",
        "header_style": chatbot.header_style or "gradient",
        "icon": chatbot.icon,
        "avatar_url": chatbot.avatar_url,
        "header_subtitle": chatbot.header_subtitle or "Online · Replies instantly",
        "border_radius": chatbot.border_radius or "rounded",
        "font_family": chatbot.font_family or "system",
        "show_branding": True if chatbot.show_branding is None else chatbot.show_branding,
        "launcher_position": chatbot.launcher_position or "bottom-right",
        "launcher_style": chatbot.launcher_style or "icon",
        "launcher_text": chatbot.launcher_text or "Chat with us",
        "proactive_greeting_enabled": bool(chatbot.proactive_greeting_enabled),
        "proactive_greeting_message": chatbot.proactive_greeting_message or "👋 Need help? Ask us anything!",
        "proactive_greeting_delay": 5 if chatbot.proactive_greeting_delay is None else chatbot.proactive_greeting_delay,
        "auto_open_delay": 0 if chatbot.auto_open_delay is None else chatbot.auto_open_delay,
        "ui_variant": chatbot.ui_variant,
        "welcome_message": chatbot.welcome_message,
        "tone": chatbot.tone,
        "faqs": [{"question": faq.question, "answer": faq.answer} for faq in chatbot.faqs],
        "lead_form_enabled": chatbot.lead_form_enabled or False,
        "lead_form_fields": lead_fields,
        "lead_form_title": chatbot.lead_form_title or "Before we start, tell us about yourself",
    }

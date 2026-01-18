from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import APIKey, Chatbot

def get_widget_context(
    x_api_key: str = Header(...),
):
    db: Session = SessionLocal()

    try:
        api_key = (
            db.query(APIKey)
            .join(Chatbot)
            .filter(APIKey.key == x_api_key)
            .first()
        )

        if not api_key:
            raise HTTPException(status_code=401, detail="Invalid API key")

        return {
            "company_id": api_key.chatbot.company_id,
            "chatbot_id": api_key.chatbot.id,
        }

    finally:
        db.close()

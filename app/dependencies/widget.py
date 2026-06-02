from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import APIKey, Chatbot, Company

def get_widget_context(
    request: Request,
    x_api_key: str | None = Header(default=None),
):
    if request.method == "OPTIONS":
        return {}

    if not x_api_key:
        raise HTTPException(status_code=400, detail="Missing API Key")

    db: Session = SessionLocal()

    try:
        api_key = (
            db.query(APIKey)
            .join(Chatbot)
            .join(Company)
            .filter(APIKey.key == x_api_key)
            .first()
        )

        if not api_key:
            raise HTTPException(status_code=401, detail="Invalid API key")

        chatbot = api_key.chatbot
        company = chatbot.company

        if not company.is_active:
             raise HTTPException(status_code=403, detail="Company suspended")

        yield {
            "company_id": company.id,
            "chatbot_id": chatbot.id,
            "company": company,
            "chatbot": chatbot,
            "master_db": db,
            "request": request
        }

    finally:
        db.close()

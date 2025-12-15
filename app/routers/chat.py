from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import handle_chat
from app.models import APIKey, Chatbot

router = APIRouter(prefix="/chat", tags=["Chat"])

def get_master_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("", response_model=ChatResponse)
def chat(
    data: ChatRequest,
    master_db: Session = Depends(get_master_db),
    x_api_key: str = Header(...)
):
    api_key = (
        master_db.query(APIKey)
        .join(Chatbot)
        .filter(APIKey.key == x_api_key)
        .first()
    )

    if not api_key:
        raise HTTPException(status_code=401, detail="Invalid API key")

    company_id = api_key.chatbot.company_id
    system_prompt = api_key.chatbot.system_prompt

    reply, session_id = handle_chat(
        company_id=company_id,
        chatbot_id=api_key.chatbot.id,
        system_prompt=system_prompt,
        message=data.message,
        session_id=data.session_id
    )


    return {
        "reply": reply,
        "session_id": session_id
    }

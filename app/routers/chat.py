from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from app.dependencies.database import get_db
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_service import handle_chat
from app.models import APIKey, Chatbot
from app.services.rate_limit_service import enforce_rate_limits

router = APIRouter(prefix="/chat", tags=["Chat"])


@router.post("", response_model=ChatResponse)
def chat(
    data: ChatRequest,
    master_db: Session = Depends(get_db),
    x_api_key: str | None = Header(default=None)
):
    if not x_api_key:
        raise HTTPException(status_code=400, detail="Missing API Key")

    # 🔐 Validate API key
    api_key = (
        master_db.query(APIKey)
        .join(Chatbot)
        .filter(APIKey.key == x_api_key)
        .first()
    )

    if not api_key:
        raise HTTPException(status_code=401, detail="Invalid API key")

    chatbot = api_key.chatbot
    company = chatbot.company

    if not company.is_active:
        raise HTTPException(
            status_code=403,
            detail="Company suspended"
        )


    # 🔒 Rate limiting
    enforce_rate_limits(
        master_db,
        company_id=company.id,
        session_id=data.session_id or "new-session"
    )

    reply, session_id = handle_chat(
        company=company,
        chatbot=chatbot,
        message=data.message,
        session_id=data.session_id,
        master_db=master_db,
        lead_id=data.lead_id,
    )


    return {
        "reply": reply,
        "session_id": session_id
    }

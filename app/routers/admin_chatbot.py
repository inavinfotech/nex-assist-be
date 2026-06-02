from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app.dependencies.database import get_db
from app.models import Chatbot, Company, APIKey, FAQ
from app.utils.api_key import generate_api_key
from app.dependencies.auth import get_current_company
from app.schemas.chatbot_admin import (
    ChatbotCreateRequest, 
    ChatbotUpdateRequest, 
    ChatbotResponse,
    FAQCreateRequest,
    FAQResponse,
    FAQGenerateAnswerRequest,
    FAQUpdateRequest
)

router = APIRouter(prefix="/admin/chatbots", tags=["Admin Chatbots"])


def check_company_active(company_id: int, db: Session):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company or not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Company account is inactive. Please contact support."
        )


# ---------------------------
# GET /admin/chatbots
# ---------------------------
@router.get("", response_model=List[ChatbotResponse])
def list_chatbots(
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    check_company_active(company_id, db)
    return (
        db.query(Chatbot)
        .filter(Chatbot.company_id == company_id)
        .all()
    )


# ---------------------------
# POST /admin/chatbots
# ---------------------------
@router.post("", response_model=ChatbotResponse)
def create_chatbot(
    payload: ChatbotCreateRequest,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    check_company_active(company_id, db)
    
    # Check limit
    company = db.query(Company).filter(Company.id == company_id).first()
    current_count = db.query(Chatbot).filter(Chatbot.company_id == company_id).count()
    
    limit = company.max_chatbots if company.max_chatbots is not None else 2
    
    if current_count >= limit:
        raise HTTPException(
            status_code=400,
            detail=f"Chatbot limit reached. Your plan allows max {limit} chatbots."
        )

    chatbot = Chatbot(
        company_id=company_id,
        name=payload.name,
        theme_color=payload.theme_color,
        ui_variant=payload.ui_variant,
        icon=payload.icon,
        tone=payload.tone,
        welcome_message=payload.welcome_message,
        custom_rules=payload.custom_rules
    )

    db.add(chatbot)
    db.commit()
    db.refresh(chatbot)
    return chatbot


# ---------------------------
# PUT /admin/chatbots/{id}
# ---------------------------
@router.put("/{chatbot_id}", response_model=ChatbotResponse)
def update_chatbot(
    chatbot_id: int,
    payload: ChatbotUpdateRequest,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    check_company_active(company_id, db)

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

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(chatbot, field, value)

    db.commit()
    db.refresh(chatbot)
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
    check_company_active(company_id, db)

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


# ---------------------------
# API Keys Management
# ---------------------------

@router.get("/{chatbot_id}/api-keys")
def list_api_keys(
    chatbot_id: int,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    check_company_active(company_id, db)

    # Verify chatbot belongs to company
    chatbot = (
        db.query(Chatbot)
        .filter(Chatbot.id == chatbot_id, Chatbot.company_id == company_id)
        .first()
    )
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    return chatbot.api_keys


@router.post("/{chatbot_id}/api-keys")
def create_api_key(
    chatbot_id: int,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    check_company_active(company_id, db)

    # Verify chatbot belongs to company
    chatbot = (
        db.query(Chatbot)
        .filter(Chatbot.id == chatbot_id, Chatbot.company_id == company_id)
        .first()
    )
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    # Check API Key Limit
    company = db.query(Company).filter(Company.id == company_id).first()
    current_key_count = db.query(APIKey).filter(APIKey.chatbot_id == chatbot_id).count()
    limit = company.max_api_keys_per_chatbot if company.max_api_keys_per_chatbot is not None else 2

    if current_key_count >= limit:
        raise HTTPException(
            status_code=400,
            detail=f"API Key limit reached. Max {limit} keys per chatbot."
        )

    new_key = APIKey(
        chatbot_id=chatbot.id,
        key=generate_api_key()
    )
    db.add(new_key)
    db.commit()
    db.refresh(new_key)

    return new_key


@router.delete("/{chatbot_id}/api-keys/{key_id}")
def revoke_api_key(
    chatbot_id: int,
    key_id: int,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    check_company_active(company_id, db)

    # Verify chatbot belongs to company
    chatbot = (
        db.query(Chatbot)
        .filter(Chatbot.id == chatbot_id, Chatbot.company_id == company_id)
        .first()
    )
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    api_key = (
        db.query(APIKey)
        .filter(APIKey.id == key_id, APIKey.chatbot_id == chatbot_id)
        .first()
    )

    if not api_key:
        raise HTTPException(status_code=404, detail="API Key not found")

    db.delete(api_key)
    db.commit()

    return {"status": "revoked"}


# ==========================================
# Chatbot Custom FAQs Management
# ==========================================

@router.get("/{chatbot_id}/faqs", response_model=List[FAQResponse])
def list_chatbot_faqs(
    chatbot_id: int,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    check_company_active(company_id, db)

    # Verify chatbot belongs to company
    chatbot = (
        db.query(Chatbot)
        .filter(Chatbot.id == chatbot_id, Chatbot.company_id == company_id)
        .first()
    )
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    return db.query(FAQ).filter(FAQ.chatbot_id == chatbot_id).all()


@router.post("/{chatbot_id}/faqs", response_model=FAQResponse)
def create_chatbot_faq(
    chatbot_id: int,
    payload: FAQCreateRequest,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    check_company_active(company_id, db)

    # Verify chatbot belongs to company
    chatbot = (
        db.query(Chatbot)
        .filter(Chatbot.id == chatbot_id, Chatbot.company_id == company_id)
        .first()
    )
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    # Create FAQ suggestion
    new_faq = FAQ(
        chatbot_id=chatbot_id,
        question=payload.question,
        answer=payload.answer
    )
    db.add(new_faq)
    db.commit()
    db.refresh(new_faq)

    return new_faq


@router.delete("/{chatbot_id}/faqs/{faq_id}")
def delete_chatbot_faq(
    chatbot_id: int,
    faq_id: int,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    check_company_active(company_id, db)

    # Verify chatbot belongs to company
    chatbot = (
        db.query(Chatbot)
        .filter(Chatbot.id == chatbot_id, Chatbot.company_id == company_id)
        .first()
    )
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    faq = (
        db.query(FAQ)
        .filter(FAQ.id == faq_id, FAQ.chatbot_id == chatbot_id)
        .first()
    )
    if not faq:
        raise HTTPException(status_code=404, detail="FAQ suggestion not found")

    db.delete(faq)
    db.commit()

    return {"status": "deleted"}


@router.put("/{chatbot_id}/faqs/{faq_id}", response_model=FAQResponse)
def update_chatbot_faq(
    chatbot_id: int,
    faq_id: int,
    payload: FAQUpdateRequest,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    check_company_active(company_id, db)

    # Verify chatbot belongs to company
    chatbot = (
        db.query(Chatbot)
        .filter(Chatbot.id == chatbot_id, Chatbot.company_id == company_id)
        .first()
    )
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    faq = (
        db.query(FAQ)
        .filter(FAQ.id == faq_id, FAQ.chatbot_id == chatbot_id)
        .first()
    )
    if not faq:
        raise HTTPException(status_code=404, detail="FAQ suggestion not found")

    faq.question = payload.question
    faq.answer = payload.answer
    db.commit()
    db.refresh(faq)

    return faq


@router.post("/{chatbot_id}/faqs/generate-answer")
def generate_chatbot_faq_answer(
    chatbot_id: int,
    payload: FAQGenerateAnswerRequest,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    check_company_active(company_id, db)

    # Verify chatbot belongs to company
    chatbot = (
        db.query(Chatbot)
        .filter(Chatbot.id == chatbot_id, Chatbot.company_id == company_id)
        .first()
    )
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    company = chatbot.company
    from app.services.ai_service import generate_ai_reply

    system_prompt = f"""
You are {chatbot.name or 'NexAssist'}, a website support chatbot.
Answer the user's question about the company based on the details below.

COMPANY DETAILS:
Name: {company.name}
Industry: {company.industry or ''}
Description: {company.description or ''}
Services: {company.services or ''}
Products: {company.products or ''}
Support Email: {company.support_email or ''}
Working Hours: {company.working_hours or ''}

MANDATORY RULES:
- Respond in EXACTLY 2 short, concise sentences.
- Be professional and helpful.
- Answer ONLY company-related support questions based on the details above.
"""
    reply = generate_ai_reply(
        system_prompt,
        [{"role": "user", "content": payload.question}]
    )

    return {"answer": reply}




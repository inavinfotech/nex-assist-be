from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import or_
from sqlalchemy.orm import Session
from typing import List, Optional

from app.dependencies.database import get_db
from app.models import Chatbot, Company, APIKey, FAQ, UnansweredQuestion, UsageLog
from app.utils.api_key import generate_api_key
from app.dependencies.auth import get_current_company
from app.utils.settings import get_setting
from app.utils.pagination import paginate_query
from app.schemas.chatbot_admin import (
    ChatbotCreateRequest, 
    ChatbotUpdateRequest, 
    ChatbotResponse,
    FAQCreateRequest,
    FAQResponse,
    FAQUpdateRequest,
    UnansweredQuestionResponse,
    UnansweredConvertRequest
)

router = APIRouter(prefix="/admin/chatbots", tags=["Admin Chatbots"])


def check_company_active(company_id: str, db: Session):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company or not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Company account is inactive. Please contact support."
        )


def _charge_branding_removal(company: Company, chatbot: Chatbot, db: Session):
    """Charge once per chatbot to unlock turning off the 'Powered by NexAssist' footer."""
    if chatbot.branding_unlocked:
        return

    cost = float(get_setting(db, "credits_for_remove_branding", "35.0"))
    if cost <= 0:
        chatbot.branding_unlocked = True
        return

    if company.credits_balance < cost:
        cost_label = int(cost) if cost.is_integer() else cost
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Turning off the 'Powered by NexAssist' footer requires {cost_label} credits, "
                f"but your balance is insufficient. Please recharge."
            ),
        )

    company.credits_balance -= cost
    chatbot.branding_unlocked = True
    usage = UsageLog(
        company_id=company.id,
        chatbot_id=chatbot.id,
        session_id=f"remove_branding_{chatbot.id}",
        messages=cost,
        response_type="remove_branding",
    )
    db.add(usage)


# ---------------------------
# GET /admin/chatbots
# ---------------------------
@router.get("", response_model=List[ChatbotResponse])
def list_chatbots(
    company_id: str = Depends(get_current_company),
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
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    check_company_active(company_id, db)
    
    # Check limit
    company = db.query(Company).filter(Company.id == company_id).first()
    current_count = db.query(Chatbot).filter(Chatbot.company_id == company_id).count()
    
    limit = company.max_chatbots if company.max_chatbots is not None else 2
    
    if current_count >= limit:
        credits_for_extra_chatbot = float(get_setting(db, "credits_for_extra_chatbot", "50.0"))
        if credits_for_extra_chatbot > 0:
            if company.credits_balance < credits_for_extra_chatbot:
                raise HTTPException(
                    status_code=status.HTTP_402_PAYMENT_REQUIRED,
                    detail=f"Chatbot limit reached. Unlocking an extra chatbot costs {credits_for_extra_chatbot} credits, but your balance is insufficient. Please recharge."
                )
            company.credits_balance -= credits_for_extra_chatbot
            company.max_chatbots = limit + 1
            usage = UsageLog(
                company_id=company_id,
                chatbot_id="system",
                session_id=f"extra_chatbot_{company_id}",
                messages=credits_for_extra_chatbot,
                response_type="extra_chatbot"
            )
            db.add(usage)
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Chatbot limit reached. Your plan allows max {limit} chatbots."
            )

    chatbot = Chatbot(
        company_id=company_id,
        name=payload.name,
        theme_color=payload.theme_color,
        secondary_color=payload.secondary_color,
        theme_mode=payload.theme_mode,
        header_style=payload.header_style,
        ui_variant=payload.ui_variant,
        icon=payload.icon,
        avatar_url=payload.avatar_url,
        header_subtitle=payload.header_subtitle,
        border_radius=payload.border_radius,
        font_family=payload.font_family,
        show_branding=True if payload.show_branding is None else payload.show_branding,
        branding_unlocked=False,
        launcher_position=payload.launcher_position,
        launcher_style=payload.launcher_style,
        launcher_text=payload.launcher_text,
        proactive_greeting_enabled=payload.proactive_greeting_enabled,
        proactive_greeting_message=payload.proactive_greeting_message,
        proactive_greeting_delay=payload.proactive_greeting_delay,
        auto_open_delay=payload.auto_open_delay,
        tone=payload.tone,
        welcome_message=payload.welcome_message,
        custom_rules=payload.custom_rules,
        lead_form_enabled=payload.lead_form_enabled,
        lead_form_fields=payload.lead_form_fields,
        lead_form_title=payload.lead_form_title,
    )

    db.add(chatbot)
    db.flush()

    if chatbot.show_branding is False:
        _charge_branding_removal(company, chatbot, db)

    db.commit()
    db.refresh(chatbot)
    return chatbot


# ---------------------------
# PUT /admin/chatbots/{id}
# ---------------------------
@router.put("/{chatbot_id}", response_model=ChatbotResponse)
def update_chatbot(
    chatbot_id: str,
    payload: ChatbotUpdateRequest,
    company_id: str = Depends(get_current_company),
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
    if update_data.get("show_branding") is False and not chatbot.branding_unlocked:
        company = db.query(Company).filter(Company.id == company_id).first()
        _charge_branding_removal(company, chatbot, db)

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
    chatbot_id: str,
    company_id: str = Depends(get_current_company),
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
    chatbot_id: str,
    company_id: str = Depends(get_current_company),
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
    chatbot_id: str,
    company_id: str = Depends(get_current_company),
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
    chatbot_id: str,
    key_id: str,
    company_id: str = Depends(get_current_company),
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
    chatbot_id: str,
    company_id: str = Depends(get_current_company),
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
    chatbot_id: str,
    payload: FAQCreateRequest,
    company_id: str = Depends(get_current_company),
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
    chatbot_id: str,
    faq_id: str,
    company_id: str = Depends(get_current_company),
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
    chatbot_id: str,
    faq_id: str,
    payload: FAQUpdateRequest,
    company_id: str = Depends(get_current_company),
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


# ==========================================
# Chatbot Unanswered Questions Management
# ==========================================

@router.get("/{chatbot_id}/unanswered", response_model=List[UnansweredQuestionResponse])
def list_chatbot_unanswered(
    chatbot_id: str,
    response: Response,
    limit: Optional[int] = None,
    offset: int = 0,
    search: Optional[str] = None,
    company_id: str = Depends(get_current_company),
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

    query = db.query(UnansweredQuestion).filter(
        UnansweredQuestion.chatbot_id == chatbot_id,
        UnansweredQuestion.status == "pending"
    )
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                UnansweredQuestion.question.ilike(term),
                UnansweredQuestion.ai_response.ilike(term),
            )
        )

    return paginate_query(
        query.order_by(UnansweredQuestion.count.desc(), UnansweredQuestion.created_at.desc()),
        response,
        limit=limit,
        offset=offset,
    )


@router.post("/{chatbot_id}/unanswered/{unanswered_id}/convert", response_model=FAQResponse)
def convert_unanswered_to_faq(
    chatbot_id: str,
    unanswered_id: str,
    payload: UnansweredConvertRequest,
    company_id: str = Depends(get_current_company),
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

    uq = (
        db.query(UnansweredQuestion)
        .filter(
            UnansweredQuestion.id == unanswered_id,
            UnansweredQuestion.chatbot_id == chatbot_id
        )
        .first()
    )
    if not uq:
        raise HTTPException(status_code=404, detail="Unanswered question not found")

    # Check and deduct credits for FAQ conversion
    credits_per_faq_convert = float(get_setting(db, "credits_per_faq_convert", "1.0"))
    company = db.query(Company).filter(Company.id == company_id).first()
    if credits_per_faq_convert > 0 and company.credits_balance < credits_per_faq_convert:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Insufficient credits. FAQ conversion costs {credits_per_faq_convert} credits."
        )

    # Determine FAQ question and answer
    faq_question = payload.question.strip() if (payload.question and payload.question.strip()) else uq.question
    faq_answer = payload.answer.strip() if (payload.answer and payload.answer.strip()) else uq.ai_response

    # Create FAQ
    new_faq = FAQ(
        chatbot_id=chatbot_id,
        question=faq_question,
        answer=faq_answer
    )
    db.add(new_faq)

    # Deduct credits
    if credits_per_faq_convert > 0:
        company.credits_balance -= credits_per_faq_convert
        if company.credits_balance < 0:
            company.credits_balance = 0.0
        usage = UsageLog(
            company_id=company_id,
            chatbot_id=chatbot_id,
            session_id=f"faq_convert_{uq.id}",
            messages=credits_per_faq_convert,
            response_type="faq_conversion"
        )
        db.add(usage)

    # Update unanswered question status
    uq.status = "converted"

    db.commit()
    db.refresh(new_faq)

    return new_faq


@router.delete("/{chatbot_id}/unanswered/{unanswered_id}")
def delete_unanswered_question(
    chatbot_id: str,
    unanswered_id: str,
    company_id: str = Depends(get_current_company),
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

    uq = (
        db.query(UnansweredQuestion)
        .filter(
            UnansweredQuestion.id == unanswered_id,
            UnansweredQuestion.chatbot_id == chatbot_id
        )
        .first()
    )
    if not uq:
        raise HTTPException(status_code=404, detail="Unanswered question not found")

    # Delete unanswered question
    db.delete(uq)
    db.commit()

    return {"status": "deleted"}







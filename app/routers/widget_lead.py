import json
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case
from app.dependencies.widget import get_widget_context
from app.schemas.lead import LeadSubmitRequest, LeadResponse
from app.models import Company, ChatSession, Lead, UsageLog
from app.utils.settings import get_setting

router = APIRouter(prefix="/widget/lead", tags=["Widget"])


@router.post("", response_model=LeadResponse)
def submit_lead(
    data: LeadSubmitRequest,
    ctx: dict = Depends(get_widget_context),
):
    chatbot = ctx["chatbot"]
    company = ctx["company"]
    db = ctx["master_db"]

    if not chatbot.lead_form_enabled:
        raise HTTPException(status_code=400, detail="Lead form is not enabled for this chatbot")

    # Check credits before processing
    credits_per_lead = float(get_setting(db, "credits_per_lead", "1.0"))
    if credits_per_lead > 0 and company.credits_balance < credits_per_lead:
        raise HTTPException(
            status_code=402,
            detail="Credits exhausted. Please recharge."
        )

    # Validate that at least one field has data
    if not any([data.name, data.email, data.phone, data.company_name]):
        raise HTTPException(status_code=400, detail="At least one field must be provided")

    # Validate required fields based on chatbot config
    try:
        required_fields = json.loads(chatbot.lead_form_fields or '[]')
    except (json.JSONDecodeError, TypeError):
        required_fields = []

    for field in required_fields:
        value = getattr(data, field, None)
        if field == "company":
            value = data.company_name
        if not value or not str(value).strip():
            raise HTTPException(
                status_code=422,
                detail=f"Field '{field}' is required"
            )

    session_id = (data.session_id or "").strip() or str(uuid.uuid4())

    lead = Lead(
        chatbot_id=chatbot.id,
        company_id=company.id,
        session_id=session_id,
        name=data.name,
        email=data.email,
        phone=data.phone,
        company_name=data.company_name,
    )

    db.add(lead)
    db.flush()

    session_obj = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.company_id == company.id)
        .first()
    )
    if not session_obj:
        session_obj = ChatSession(
            id=session_id,
            company_id=company.id,
            chatbot_id=chatbot.id,
            lead_id=lead.id,
        )
        db.add(session_obj)
    else:
        if not session_obj.chatbot_id:
            session_obj.chatbot_id = chatbot.id
        session_obj.lead_id = lead.id

    # Deduct credits for the lead capture and write usage log
    if credits_per_lead > 0:
        db.query(Company).filter(Company.id == company.id).update(
            {
                Company.credits_balance: case(
                    (Company.credits_balance > credits_per_lead, Company.credits_balance - credits_per_lead),
                    else_=0.0,
                )
            },
            synchronize_session="fetch",
        )

        usage = UsageLog(
            company_id=company.id,
            chatbot_id=chatbot.id,
            session_id=session_id,
            messages=credits_per_lead,
            response_type="lead"
        )
        db.add(usage)

    db.commit()
    db.refresh(lead)

    return lead


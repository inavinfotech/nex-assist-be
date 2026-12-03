import csv
import io
from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session
from typing import List, Optional

from app.dependencies.database import get_db
from app.dependencies.auth import get_current_company
from app.models import Chatbot, Company, Lead
from app.schemas.lead import LeadResponse
from app.utils.pagination import paginate_query

router = APIRouter(prefix="/admin/chatbots", tags=["Admin Leads"])


def _verify_chatbot_ownership(chatbot_id: str, company_id: str, db: Session) -> Chatbot:
    """Verify chatbot belongs to the authenticated company."""
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company or not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Company account is inactive."
        )

    chatbot = (
        db.query(Chatbot)
        .filter(Chatbot.id == chatbot_id, Chatbot.company_id == company_id)
        .first()
    )
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot not found")

    return chatbot


# ---------------------------
# GET /admin/chatbots/{id}/leads
# ---------------------------
@router.get("/{chatbot_id}/leads", response_model=List[LeadResponse])
def list_leads(
    chatbot_id: str,
    response: Response,
    limit: Optional[int] = None,
    offset: int = 0,
    search: Optional[str] = None,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    _verify_chatbot_ownership(chatbot_id, company_id, db)

    query = db.query(Lead).filter(Lead.chatbot_id == chatbot_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Lead.name.ilike(term),
                Lead.email.ilike(term),
                Lead.phone.ilike(term),
                Lead.company_name.ilike(term),
            )
        )

    return paginate_query(
        query.order_by(Lead.created_at.desc()),
        response,
        limit=limit,
        offset=offset,
    )


# ---------------------------
# GET /admin/chatbots/{id}/leads/export
# ---------------------------
@router.get("/{chatbot_id}/leads/export")
def export_leads(
    chatbot_id: str,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    chatbot = _verify_chatbot_ownership(chatbot_id, company_id, db)

    leads = (
        db.query(Lead)
        .filter(Lead.chatbot_id == chatbot_id)
        .order_by(Lead.created_at.desc())
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Name", "Email", "Phone", "Company", "Session ID", "Created At"])

    for lead in leads:
        writer.writerow([
            lead.id,
            lead.name or "",
            lead.email or "",
            lead.phone or "",
            lead.company_name or "",
            lead.session_id or "",
            lead.created_at.isoformat() if lead.created_at else "",
        ])

    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=leads_{chatbot.name}_{chatbot_id}.csv"
        },
    )


# ---------------------------
# DELETE /admin/chatbots/{id}/leads/{lead_id}
# ---------------------------
@router.delete("/{chatbot_id}/leads/{lead_id}")
def delete_lead(
    chatbot_id: str,
    lead_id: str,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    _verify_chatbot_ownership(chatbot_id, company_id, db)

    lead = (
        db.query(Lead)
        .filter(Lead.id == lead_id, Lead.chatbot_id == chatbot_id)
        .first()
    )
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    db.delete(lead)
    db.commit()

    return {"status": "deleted"}

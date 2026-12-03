import csv
import io
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.dependencies.auth import get_current_company
from app.dependencies.database import get_db
from app.models import ChatSession, Chatbot, Company, Lead, Message, UsageLog
from app.schemas.conversation import (
    ConversationDetailResponse,
    ConversationLeadInfo,
    ConversationSummaryResponse,
)

router = APIRouter(prefix="/admin/conversations", tags=["Admin Conversations"])


def _verify_company_active(company_id: str, db: Session):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company or not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Company account is inactive.",
        )


def _resolve_session_chatbot_ids(
    session_ids: List[str],
    direct_map: dict,
    db: Session,
) -> dict:
    """Resolve chatbot_id for sessions, falling back to UsageLog / Lead for older rows."""
    resolved = {sid: cid for sid, cid in direct_map.items() if cid}
    missing = [sid for sid in session_ids if sid not in resolved]
    if not missing:
        return resolved

    usage_rows = (
        db.query(UsageLog.session_id, UsageLog.chatbot_id)
        .filter(UsageLog.session_id.in_(missing), UsageLog.chatbot_id != "system")
        .all()
    )
    for sid, cid in usage_rows:
        if sid and cid and sid not in resolved:
            resolved[sid] = cid

    still_missing = [sid for sid in missing if sid not in resolved]
    if still_missing:
        lead_rows = (
            db.query(Lead.session_id, Lead.chatbot_id)
            .filter(Lead.session_id.in_(still_missing))
            .all()
        )
        for sid, cid in lead_rows:
            if sid and cid and sid not in resolved:
                resolved[sid] = cid

    return resolved


def _get_owned_session(session_id: str, company_id: str, db: Session) -> ChatSession:
    session = (
        db.query(ChatSession)
        .filter(ChatSession.id == session_id, ChatSession.company_id == company_id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return session


def _lead_to_info(lead: Optional[Lead]) -> Optional[ConversationLeadInfo]:
    if not lead:
        return None
    return ConversationLeadInfo(
        id=lead.id,
        name=lead.name,
        email=lead.email,
        phone=lead.phone,
        company_name=lead.company_name,
    )


@router.get("", response_model=List[ConversationSummaryResponse])
def list_conversations(
    response: Response,
    chatbot_id: Optional[str] = None,
    search: Optional[str] = None,
    has_lead: Optional[bool] = None,
    limit: int = 20,
    offset: int = 0,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    _verify_company_active(company_id, db)

    # Subquery: message count & latest message time per session
    msg_stats_sq = (
        db.query(
            Message.session_id.label("session_id"),
            func.count(Message.id).label("msg_count"),
            func.max(Message.created_at).label("last_msg_at"),
        )
        .filter(Message.company_id == company_id)
        .group_by(Message.session_id)
        .subquery()
    )

    last_activity_expr = func.coalesce(msg_stats_sq.c.last_msg_at, ChatSession.created_at)

    query = (
        db.query(
            ChatSession,
            func.coalesce(msg_stats_sq.c.msg_count, 0).label("msg_count"),
            last_activity_expr.label("last_activity_at"),
        )
        .outerjoin(msg_stats_sq, ChatSession.id == msg_stats_sq.c.session_id)
        .filter(ChatSession.company_id == company_id)
    )

    if chatbot_id:
        usage_session_sq = (
            db.query(UsageLog.session_id)
            .filter(UsageLog.company_id == company_id, UsageLog.chatbot_id == chatbot_id)
        )
        lead_session_sq = (
            db.query(Lead.session_id)
            .filter(Lead.company_id == company_id, Lead.chatbot_id == chatbot_id)
        )
        query = query.filter(
            or_(
                ChatSession.chatbot_id == chatbot_id,
                ChatSession.id.in_(usage_session_sq),
                ChatSession.id.in_(lead_session_sq),
            )
        )

    if has_lead is True:
        lead_session_sq = (
            db.query(Lead.session_id)
            .filter(Lead.company_id == company_id, Lead.session_id.isnot(None))
        )
        query = query.filter(
            or_(
                ChatSession.lead_id.isnot(None),
                ChatSession.id.in_(lead_session_sq),
            )
        )

    if search and search.strip():
        term = f"%{search.strip()}%"
        msg_match_sq = (
            db.query(Message.session_id)
            .filter(Message.company_id == company_id, Message.message.ilike(term))
        )
        lead_session_match_sq = (
            db.query(Lead.session_id)
            .filter(
                Lead.company_id == company_id,
                Lead.session_id.isnot(None),
                or_(
                    Lead.name.ilike(term),
                    Lead.email.ilike(term),
                    Lead.phone.ilike(term),
                    Lead.company_name.ilike(term),
                ),
            )
        )
        lead_id_match_sq = (
            db.query(Lead.id)
            .filter(
                Lead.company_id == company_id,
                or_(
                    Lead.name.ilike(term),
                    Lead.email.ilike(term),
                    Lead.phone.ilike(term),
                    Lead.company_name.ilike(term),
                ),
            )
        )
        query = query.filter(
            or_(
                ChatSession.id.ilike(term),
                ChatSession.id.in_(msg_match_sq),
                ChatSession.id.in_(lead_session_match_sq),
                ChatSession.lead_id.in_(lead_id_match_sq),
            )
        )

    total = query.count()
    response.headers["X-Total-Count"] = str(total)

    safe_limit = max(1, min(limit, 100))
    safe_offset = max(0, offset)
    rows = (
        query.order_by(last_activity_expr.desc())
        .offset(safe_offset)
        .limit(safe_limit)
        .all()
    )

    if not rows:
        return []

    session_ids = [s.id for s, _, _ in rows]
    direct_bot_map = {s.id: s.chatbot_id for s, _, _ in rows}
    resolved_bot_map = _resolve_session_chatbot_ids(session_ids, direct_bot_map, db)

    # Fetch chatbot names for this company
    bot_names = {
        b.id: b.name
        for b in db.query(Chatbot.id, Chatbot.name)
        .filter(Chatbot.company_id == company_id)
        .all()
    }

    # Fetch latest message snippet per session in page
    page_messages = (
        db.query(Message)
        .filter(Message.company_id == company_id, Message.session_id.in_(session_ids))
        .order_by(Message.created_at.desc())
        .all()
    )
    last_msg_map = {}
    for m in page_messages:
        if m.session_id not in last_msg_map:
            last_msg_map[m.session_id] = m

    # Fetch leads linked to these sessions (via ChatSession.lead_id or Lead.session_id)
    direct_lead_ids = [s.lead_id for s, _, _ in rows if s.lead_id]
    page_leads = (
        db.query(Lead)
        .filter(
            Lead.company_id == company_id,
            or_(
                Lead.session_id.in_(session_ids),
                Lead.id.in_(direct_lead_ids) if direct_lead_ids else False,
            ),
        )
        .order_by(Lead.created_at.desc())
        .all()
    )
    lead_by_id = {ld.id: ld for ld in page_leads}
    lead_by_session = {}
    for ld in page_leads:
        if ld.session_id and ld.session_id not in lead_by_session:
            lead_by_session[ld.session_id] = ld

    results = []
    for session_obj, msg_count, last_activity_at in rows:
        cid = resolved_bot_map.get(session_obj.id)
        last_msg = last_msg_map.get(session_obj.id)
        matched_lead = (
            lead_by_id.get(session_obj.lead_id)
            if session_obj.lead_id
            else None
        ) or lead_by_session.get(session_obj.id)
        results.append(
            ConversationSummaryResponse(
                id=session_obj.id,
                chatbot_id=cid,
                chatbot_name=bot_names.get(cid) if cid else None,
                message_count=int(msg_count or 0),
                last_message=last_msg.message if last_msg else None,
                last_sender=last_msg.sender if last_msg else None,
                last_activity_at=last_activity_at or session_obj.created_at,
                created_at=session_obj.created_at,
                lead=_lead_to_info(matched_lead),
            )
        )

    return results


@router.get("/{session_id}", response_model=ConversationDetailResponse)
def get_conversation_detail(
    session_id: str,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    _verify_company_active(company_id, db)
    session_obj = _get_owned_session(session_id, company_id, db)

    messages = (
        db.query(Message)
        .filter(Message.company_id == company_id, Message.session_id == session_id)
        .order_by(Message.created_at.asc())
        .all()
    )

    resolved_map = _resolve_session_chatbot_ids(
        [session_id], {session_id: session_obj.chatbot_id}, db
    )
    cid = resolved_map.get(session_id)
    chatbot_name = None
    if cid:
        bot = db.query(Chatbot.name).filter(Chatbot.id == cid).first()
        chatbot_name = bot[0] if bot else None

    lead = None
    if session_obj.lead_id:
        lead = (
            db.query(Lead)
            .filter(Lead.id == session_obj.lead_id, Lead.company_id == company_id)
            .first()
        )
    if not lead:
        lead = (
            db.query(Lead)
            .filter(Lead.company_id == company_id, Lead.session_id == session_id)
            .order_by(Lead.created_at.desc())
            .first()
        )

    return ConversationDetailResponse(
        id=session_obj.id,
        chatbot_id=cid,
        chatbot_name=chatbot_name,
        created_at=session_obj.created_at,
        lead=_lead_to_info(lead),
        messages=messages,
    )


@router.get("/{session_id}/export")
def export_conversation(
    session_id: str,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    _verify_company_active(company_id, db)
    _get_owned_session(session_id, company_id, db)

    messages = (
        db.query(Message)
        .filter(Message.company_id == company_id, Message.session_id == session_id)
        .order_by(Message.created_at.asc())
        .all()
    )

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Timestamp", "Sender", "Message"])
    for m in messages:
        writer.writerow([
            m.created_at.isoformat() if m.created_at else "",
            "Visitor" if m.sender == "user" else "Assistant",
            m.message,
        ])
    output.seek(0)

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=transcript_{session_id[:12]}.csv"
        },
    )


@router.delete("/{session_id}")
def delete_conversation(
    session_id: str,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    _verify_company_active(company_id, db)
    session_obj = _get_owned_session(session_id, company_id, db)
    db.delete(session_obj)
    db.commit()
    return {"status": "deleted"}


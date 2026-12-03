from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from sqlalchemy import func, cast, Date, or_

from app.dependencies.database import get_db
from app.models import UsageLog, Chatbot, Company, Message
from app.dependencies.auth import get_target_company
from app.utils.pagination import paginate_query

router = APIRouter(prefix="/admin/usage", tags=["Admin - Usage"])


@router.get("/credits")
def credits_usage(
    company_id: str = Depends(get_target_company),
    db: Session = Depends(get_db),
):
    total_used = (
        db.query(func.sum(UsageLog.messages))
        .filter(UsageLog.company_id == company_id)
        .scalar()
        or 0
    )

    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    last_30_days = (
        db.query(func.sum(UsageLog.messages))
        .filter(
            UsageLog.company_id == company_id,
            UsageLog.created_at >= thirty_days_ago
        )
        .scalar()
        or 0
    )

    return {
        "total_credits_used": total_used,
        "credits_used_last_30_days": last_30_days
    }

@router.get("/logs")
def usage_logs(
    response: Response,
    company_id: str = Depends(get_target_company),
    db: Session = Depends(get_db),
    limit: int = 25,
    offset: int = 0,
    search: Optional[str] = None,
):
    query = db.query(UsageLog).filter(UsageLog.company_id == company_id)

    if search and search.strip():
        term = f"%{search.strip()}%"
        matching_sessions = (
            db.query(Message.session_id)
            .filter(
                Message.company_id == company_id,
                Message.sender == "user",
                Message.message.ilike(term),
            )
            .distinct()
        )
        query = query.filter(
            or_(
                UsageLog.session_id.ilike(term),
                UsageLog.chatbot_id.ilike(term),
                UsageLog.session_id.in_(matching_sessions),
            )
        )

    logs = paginate_query(
        query.order_by(UsageLog.created_at.desc()),
        response,
        limit=limit,
        offset=offset,
    )

    session_ids = list({log.session_id for log in logs if log.response_type != "lead"})
    messages_by_session = {}
    if session_ids:
        user_msgs = (
            db.query(Message)
            .filter(
                Message.company_id == company_id,
                Message.session_id.in_(session_ids),
                Message.sender == "user",
            )
            .all()
        )
        for msg in user_msgs:
            messages_by_session.setdefault(msg.session_id, []).append(msg)

    result = []
    for log in logs:
        log_dict = {
            "id": log.id,
            "company_id": log.company_id,
            "chatbot_id": log.chatbot_id,
            "session_id": log.session_id,
            "messages": log.messages,
            "latency_ms": log.latency_ms,
            "response_type": log.response_type or "standard",
            "created_at": log.created_at,
            "user_message": "Unknown"
        }

        # Fetch user message closest in time within the same session
        if log.response_type == "lead":
            log_dict["user_message"] = "Lead Form Submitted"
        else:
            session_msgs = messages_by_session.get(log.session_id)
            if session_msgs:
                closest = min(session_msgs, key=lambda m: abs((m.created_at - log.created_at).total_seconds()))
                log_dict["user_message"] = closest.message

        result.append(log_dict)

    return result


@router.get("/daily")
def daily_usage(
    company_id: str = Depends(get_target_company),
    db: Session = Depends(get_db),
):
    date_col = cast(UsageLog.created_at, Date).label("date")

    rows = (
        db.query(
            date_col,
            func.count(UsageLog.id).label("messages"),
        )
        .filter(UsageLog.company_id == company_id)
        .group_by(date_col)
        .order_by(date_col)
        .all()
    )

    return [
        {
            "date": r.date.isoformat() if hasattr(r.date, "isoformat") else r.date,
            "messages": r.messages,
        }
        for r in rows
    ]

@router.get("/chatbots")
def chatbot_usage(
    company_id: str = Depends(get_target_company),
    db: Session = Depends(get_db)
):
    rows = (
        db.query(
            Chatbot.id,
            Chatbot.name,
            func.count(UsageLog.id).label("messages")
        )
        .join(UsageLog, UsageLog.chatbot_id == Chatbot.id)
        .filter(UsageLog.company_id == company_id)
        .group_by(Chatbot.id, Chatbot.name)
        .all()
    )

    return [
        {
            "chatbot_id": cid,
            "chatbot_name": name,
            "messages": messages
        }
        for cid, name, messages in rows
    ]


@router.get("/latency")
def latency_stats(
    company_id: str = Depends(get_target_company),
    db: Session = Depends(get_db)
):
    row = (
        db.query(
            func.avg(UsageLog.latency_ms),
            func.max(UsageLog.latency_ms),
            func.min(UsageLog.latency_ms)
        )
        .filter(UsageLog.company_id == company_id)
        .first()
    )

    return {
        "avg_latency_ms": int(row[0] or 0),
        "max_latency_ms": row[1] or 0,
        "min_latency_ms": row[2] or 0
    }

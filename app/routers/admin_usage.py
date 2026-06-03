from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, cast, Date

from app.dependencies.database import get_db
from app.models import UsageLog, Chatbot, Company
from app.dependencies.auth import get_target_company
from app.database_tenant import get_tenant_db
from app.models_tenant import Message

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

    last_30_days = (
        db.query(func.sum(UsageLog.messages))
        .filter(
            UsageLog.company_id == company_id,
            UsageLog.created_at >= func.datetime("now", "-30 days")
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
    company_id: str = Depends(get_target_company),
    db: Session = Depends(get_db),
    limit: int = 100,
    offset: int = 0
):
    logs = (
        db.query(UsageLog)
        .filter(UsageLog.company_id == company_id)
        .order_by(UsageLog.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    tenant_db = get_tenant_db(company_id)
    result = []
    try:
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
                user_msgs = (
                    tenant_db.query(Message)
                    .filter(Message.session_id == log.session_id, Message.sender == "user")
                    .all()
                )
                if user_msgs:
                    closest = min(user_msgs, key=lambda m: abs((m.created_at - log.created_at).total_seconds()))
                    log_dict["user_message"] = closest.message
                
            result.append(log_dict)

    finally:
        tenant_db.close()
        
    return result


@router.get("/daily")
def daily_usage(
    company_id: str = Depends(get_target_company),
    db: Session = Depends(get_db),
):
    date_col = func.strftime(
        "%Y-%m-%d",
        UsageLog.created_at
    ).label("date")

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
            "date": r.date,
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
        .group_by(Chatbot.id)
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

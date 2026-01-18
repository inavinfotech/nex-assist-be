from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, cast, Date

from app.database import SessionLocal
from app.models import UsageLog, Chatbot, Company
from app.dependencies.auth import get_current_company

router = APIRouter(prefix="/admin/usage", tags=["Admin - Usage"])


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("/credits")
def credits_usage(
    company_id: int = Depends(get_current_company),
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
    company_id: int = Depends(get_current_company),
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

    return logs


@router.get("/daily")
def daily_usage(
    company_id: int = Depends(get_current_company),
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
    company_id: int = Depends(get_current_company),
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
    company_id: int = Depends(get_current_company),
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

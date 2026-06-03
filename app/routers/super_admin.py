from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from pydantic import BaseModel
from typing import Optional
from app.dependencies.database import get_db
from app.models import Company, UsageLog
from app.dependencies.super_admin import get_super_admin

router = APIRouter(prefix="/super", tags=["Super Admin"])


@router.get("/companies")
def list_companies(
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    return db.query(Company).all()


@router.get("/companies/{company_id}")
def get_company(
    company_id: str,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")
    return company


@router.post("/companies/{company_id}/credits")
def adjust_credits(
    company_id: str,
    amount: float,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")

    company.credits_balance += amount
    if company.credits_balance < 0:
        company.credits_balance = 0

    db.commit()
    return {
        "company_id": company.id,
        "credits_balance": company.credits_balance
    }


@router.post("/companies/{company_id}/toggle")
def toggle_company(
    company_id: str,
    active: bool,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")

    company.is_active = active
    db.commit()
    return {"status": "updated", "active": company.is_active}


@router.get("/usage/summary")
def usage_summary(
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    return {
        "total_messages": db.query(UsageLog).count(),
        "by_company": db.query(
            UsageLog.company_id
        ).distinct().count()
    }

@router.get("/usage/daily")
def system_daily_usage(
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    date_col = func.strftime("%Y-%m-%d", UsageLog.created_at).label("date")
    rows = (
        db.query(date_col, func.count(UsageLog.id).label("messages"))
        .group_by(date_col)
        .order_by(date_col)
        .all()
    )
    return [{"date": r.date, "messages": r.messages} for r in rows]


class CompanyLimitsUpdate(BaseModel):
    max_chatbots: Optional[int] = None
    max_api_keys_per_chatbot: Optional[int] = None


@router.post("/companies/{company_id}/limits")
def update_company_limits(
    company_id: str,
    limits: CompanyLimitsUpdate,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")

    if limits.max_chatbots is not None:
        company.max_chatbots = limits.max_chatbots
    
    if limits.max_api_keys_per_chatbot is not None:
        company.max_api_keys_per_chatbot = limits.max_api_keys_per_chatbot

    db.commit()
    db.refresh(company)
    
    return {
        "status": "updated",
        "max_chatbots": company.max_chatbots,
        "max_api_keys_per_chatbot": company.max_api_keys_per_chatbot
    }


class SettingsUpdateRequest(BaseModel):
    price_per_credit: float
    messages_per_credit: int
    credits_per_lead: float = 1.0


from app.utils.settings import get_setting, set_setting

@router.get("/settings")
def get_system_settings(
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    price = float(get_setting(db, "price_per_credit", "1.0"))
    messages = int(get_setting(db, "messages_per_credit", "1"))
    credits_per_lead = float(get_setting(db, "credits_per_lead", "1.0"))
    return {
        "price_per_credit": price,
        "messages_per_credit": messages,
        "credits_per_lead": credits_per_lead
    }


@router.post("/settings")
def update_system_settings(
    data: SettingsUpdateRequest,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    if data.price_per_credit <= 0 or data.messages_per_credit <= 0:
        raise HTTPException(status_code=400, detail="Pricing parameters must be positive")
    if data.credits_per_lead < 0:
        raise HTTPException(status_code=400, detail="Credits per lead cannot be negative")
    
    set_setting(db, "price_per_credit", str(data.price_per_credit))
    set_setting(db, "messages_per_credit", str(data.messages_per_credit))
    set_setting(db, "credits_per_lead", str(data.credits_per_lead))
    
    return {
        "status": "updated",
        "price_per_credit": data.price_per_credit,
        "messages_per_credit": data.messages_per_credit,
        "credits_per_lead": data.credits_per_lead
    }


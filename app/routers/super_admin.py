from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import Company, UsageLog
from app.dependencies.super_admin import get_super_admin

router = APIRouter(prefix="/super", tags=["Super Admin"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/companies")
def list_companies(
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    return db.query(Company).all()


@router.get("/companies/{company_id}")
def get_company(
    company_id: int,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")
    return company


@router.post("/companies/{company_id}/credits")
def adjust_credits(
    company_id: int,
    amount: int,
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
    company_id: int,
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

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Company
from app.dependencies.auth import get_current_company
from app.schemas.credits import CreditsResponse, AddCreditsRequest

router = APIRouter(prefix="/admin/credits", tags=["Admin Credits"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("", response_model=CreditsResponse)
def get_credits(
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")
    return {"credits_balance": company.credits_balance}

@router.post("/add", response_model=CreditsResponse)
def add_credits(
    data: AddCreditsRequest,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    if data.amount <= 0:
        raise HTTPException(400, "Invalid credit amount")

    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")

    company.credits_balance += data.amount
    db.commit()
    db.refresh(company)

    return {"credits_balance": company.credits_balance}

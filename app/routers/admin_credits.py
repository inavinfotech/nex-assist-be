from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.dependencies.database import get_db
from app.models import Company
from app.dependencies.auth import get_current_company
from app.dependencies.super_admin import get_super_admin
from app.schemas.credits import CreditsResponse, AddCreditsRequest
from app.utils.settings import get_setting

router = APIRouter(prefix="/admin/credits", tags=["Admin Credits"])

@router.get("", response_model=CreditsResponse)
def get_credits(
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")
    remove_branding_cost = float(get_setting(db, "credits_for_remove_branding", "35.0"))
    return {
        "credits_balance": company.credits_balance,
        "credits_for_remove_branding": remove_branding_cost,
    }

@router.post("/add", response_model=CreditsResponse)
def add_credits(
    data: AddCreditsRequest,
    payload: dict = Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    """Only super_admin can add credits. Requires company_id in request body."""
    if data.amount <= 0:
        raise HTTPException(400, "Invalid credit amount")

    if not data.company_id:
        raise HTTPException(400, "company_id is required")

    company = db.query(Company).filter(Company.id == data.company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")

    company.credits_balance += data.amount
    db.commit()
    db.refresh(company)

    return {"credits_balance": company.credits_balance}

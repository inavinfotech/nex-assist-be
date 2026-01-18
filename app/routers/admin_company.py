from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import Company
from app.schemas.company_admin import CompanyUpdateRequest, CompanyResponse
from app.dependencies.auth import get_current_company

router = APIRouter(prefix="/admin/company", tags=["Admin - Company"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.put("", response_model=CompanyResponse)
def update_company(
    data: CompanyUpdateRequest,
    company_id: int = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()

    if not company:
        raise HTTPException(404, "Company not found")

    for field, value in data.dict(exclude_unset=True).items():
        setattr(company, field, value)

    db.commit()
    db.refresh(company)
    return company

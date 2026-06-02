from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.dependencies.database import get_db
from app.models import Company
from app.schemas.company_admin import CompanyUpdateRequest, CompanyResponse
from app.dependencies.auth import get_current_company

router = APIRouter(prefix="/admin/company", tags=["Admin - Company"])


@router.get("", response_model=CompanyResponse)
def get_company_profile(
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")
        
    if not company.is_active:
        raise HTTPException(403, "Company account is inactive. Please contact support.")

    return company


@router.put("", response_model=CompanyResponse)
def update_company(
    data: CompanyUpdateRequest,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()

    if not company:
        raise HTTPException(404, "Company not found")

    if not company.is_active:
        raise HTTPException(403, "Company account is inactive. Please contact support.")

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(company, field, value)

    db.commit()
    db.refresh(company)
    return company


@router.get("/api-key")
def get_api_key(
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    # Find the first chatbot's API key (MVP)
    # In future, we might list all keys or keys per chatbot
    from app.models import APIKey, Chatbot
    
    api_key = (
        db.query(APIKey)
        .join(Chatbot)
        .filter(Chatbot.company_id == company_id)
        .first()
    )
    
    if not api_key:
        raise HTTPException(404, "No API key found for this company")
        
    return {"api_key": api_key.key}

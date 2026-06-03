from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime
from typing import List

from app.dependencies.database import get_db
from app.dependencies.auth import get_current_company
from app.models import Company, Transaction
from app.schemas.billing import PurchaseCreditsRequest, TransactionResponse

router = APIRouter(prefix="/admin/billing", tags=["Billing"])


@router.get("/transactions", response_model=List[TransactionResponse])
def get_transactions(
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    """Retrieve the transaction logs / invoices for the company."""
    txs = db.query(Transaction).filter(
        Transaction.company_id == company_id
    ).order_by(Transaction.created_at.desc()).all()
    
    return txs


from app.utils.settings import get_setting

@router.get("/pricing-info")
def get_pricing_info(
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    """Retrieve credit pricing settings for company admin overview."""
    price = float(get_setting(db, "price_per_credit", "1.0"))
    messages = int(get_setting(db, "messages_per_credit", "1"))
    credits_per_lead = float(get_setting(db, "credits_per_lead", "1.0"))
    return {
        "price_per_credit": price,
        "messages_per_credit": messages,
        "credits_per_lead": credits_per_lead
    }


@router.post("/purchase")
def purchase_credits(
    data: PurchaseCreditsRequest,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    """Block self-service credit additions."""
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Self-service credit purchases are disabled. Please contact the system administrator to allocate credits."
    )

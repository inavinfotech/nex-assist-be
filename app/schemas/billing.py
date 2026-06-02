from pydantic import BaseModel
from datetime import datetime

class PurchaseCreditsRequest(BaseModel):
    amount: int
    payment_method: str = "mock_stripe"
    mock_success: bool = True

class TransactionResponse(BaseModel):
    id: str
    amount: int
    type: str
    gateway_ref: str
    created_at: datetime

    class Config:
        from_attributes = True

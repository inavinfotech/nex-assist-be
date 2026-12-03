from pydantic import BaseModel
from typing import Optional

class CreditsResponse(BaseModel):
    credits_balance: float
    credits_for_remove_branding: Optional[float] = 35.0

class AddCreditsRequest(BaseModel):
    company_id: str
    amount: float

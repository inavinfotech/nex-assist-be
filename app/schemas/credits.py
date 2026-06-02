from pydantic import BaseModel

class CreditsResponse(BaseModel):
    credits_balance: float

class AddCreditsRequest(BaseModel):
    company_id: str
    amount: float

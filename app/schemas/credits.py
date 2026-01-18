from pydantic import BaseModel

class CreditsResponse(BaseModel):
    credits_balance: int

class AddCreditsRequest(BaseModel):
    amount: int

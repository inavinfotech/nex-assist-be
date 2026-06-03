from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class LeadSubmitRequest(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    company_name: Optional[str] = None
    session_id: Optional[str] = None


class LeadResponse(BaseModel):
    id: str
    chatbot_id: str
    company_id: str
    session_id: Optional[str]
    name: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    company_name: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True

from pydantic import BaseModel, Field, EmailStr
from typing import Optional

class CompanyUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    industry: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = Field(None, max_length=5000)
    services: Optional[str] = Field(None, max_length=5000)
    products: Optional[str] = Field(None, max_length=5000)
    support_email: Optional[EmailStr] = None
    working_hours: Optional[str] = Field(None, max_length=100)
    allowed_topics: Optional[str] = Field(None, max_length=2000)
    restricted_topics: Optional[str] = Field(None, max_length=2000)


class CompanyResponse(BaseModel):
    id: str
    name: str
    email: str
    industry: Optional[str]
    description: Optional[str]
    services: Optional[str]
    products: Optional[str]
    support_email: Optional[str]
    working_hours: Optional[str]
    allowed_topics: Optional[str]
    restricted_topics: Optional[str]
    is_active: bool

    # Limits
    max_chatbots: Optional[int] = 2
    max_api_keys_per_chatbot: Optional[int] = 2

    class Config:
        from_attributes = True

from pydantic import BaseModel
from typing import Optional

class CompanyUpdateRequest(BaseModel):
    industry: Optional[str] = None
    description: Optional[str] = None
    services: Optional[str] = None
    products: Optional[str] = None
    support_email: Optional[str] = None
    working_hours: Optional[str] = None
    allowed_topics: Optional[str] = None
    restricted_topics: Optional[str] = None


class CompanyResponse(BaseModel):
    id: int
    name: str
    industry: Optional[str]
    description: Optional[str]

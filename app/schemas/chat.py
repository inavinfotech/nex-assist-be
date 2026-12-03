from pydantic import BaseModel, Field
from typing import Optional

class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    session_id: Optional[str] = None
    lead_id: Optional[str] = None

class ChatResponse(BaseModel):
    reply: str
    session_id: str

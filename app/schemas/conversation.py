from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel


class ConversationLeadInfo(BaseModel):
    id: str
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    company_name: Optional[str] = None


class ConversationSummaryResponse(BaseModel):
    id: str
    chatbot_id: Optional[str] = None
    chatbot_name: Optional[str] = None
    message_count: int
    last_message: Optional[str] = None
    last_sender: Optional[str] = None
    last_activity_at: datetime
    created_at: datetime
    lead: Optional[ConversationLeadInfo] = None


class ConversationMessageResponse(BaseModel):
    id: str
    sender: str
    message: str
    created_at: datetime

    class Config:
        from_attributes = True


class ConversationDetailResponse(BaseModel):
    id: str
    chatbot_id: Optional[str] = None
    chatbot_name: Optional[str] = None
    created_at: datetime
    lead: Optional[ConversationLeadInfo] = None
    messages: List[ConversationMessageResponse]


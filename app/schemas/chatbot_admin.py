from pydantic import BaseModel
from typing import Optional, Literal

class ChatbotCreateRequest(BaseModel):
    name: Optional[str] = "NexAssist"
    theme_color: Optional[str] = "#2563eb"
    ui_variant: Literal["compact", "expanded"] = "compact"
    icon: Optional[str] = "default"
    tone: Literal["professional", "friendly", "minimal"] = "professional"
    welcome_message: Optional[str] = None
    custom_rules: Optional[str] = None


class ChatbotUpdateRequest(BaseModel):
    name: Optional[str] = None
    theme_color: Optional[str] = None
    ui_variant: Optional[Literal["compact", "expanded"]] = None
    icon: Optional[str] = None
    tone: Optional[Literal["professional", "friendly", "minimal"]] = None
    welcome_message: Optional[str] = None
    custom_rules: Optional[str] = None


class ChatbotResponse(BaseModel):
    id: int
    name: str
    theme_color: str
    ui_variant: str
    icon: str
    tone: str
    welcome_message: Optional[str]
    custom_rules: Optional[str]

    class Config:
        from_attributes = True


class FAQCreateRequest(BaseModel):
    question: str
    answer: str


class FAQUpdateRequest(BaseModel):
    question: str
    answer: str


class FAQGenerateAnswerRequest(BaseModel):
    question: str


class FAQResponse(BaseModel):
    id: int
    chatbot_id: int
    question: str
    answer: str

    class Config:
        from_attributes = True



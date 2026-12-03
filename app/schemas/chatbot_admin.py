from pydantic import BaseModel, Field
from typing import Optional, Literal

class ChatbotCreateRequest(BaseModel):
    name: Optional[str] = "NexAssist"
    theme_color: Optional[str] = "#5b62e6"
    secondary_color: Optional[str] = "#8f5cf6"
    theme_mode: Literal["light", "dark", "auto"] = "light"
    header_style: Literal["solid", "gradient", "minimal"] = "gradient"
    ui_variant: Literal["compact", "expanded"] = "compact"
    icon: Optional[str] = "default"
    avatar_url: Optional[str] = None
    header_subtitle: Optional[str] = "Online · Replies instantly"
    border_radius: Literal["sharp", "rounded", "pill"] = "rounded"
    font_family: Literal["system", "inherit", "serif", "mono"] = "system"
    show_branding: Optional[bool] = True
    launcher_position: Literal["bottom-right", "bottom-left"] = "bottom-right"
    launcher_style: Literal["icon", "pill"] = "icon"
    launcher_text: Optional[str] = "Chat with us"
    proactive_greeting_enabled: Optional[bool] = False
    proactive_greeting_message: Optional[str] = "👋 Need help? Ask us anything!"
    proactive_greeting_delay: int = Field(default=5, ge=0, le=120)
    auto_open_delay: int = Field(default=0, ge=0, le=120)
    tone: Literal["professional", "friendly", "minimal"] = "professional"
    welcome_message: Optional[str] = None
    custom_rules: Optional[str] = None
    lead_form_enabled: Optional[bool] = False
    lead_form_fields: Optional[str] = '["name","email"]'
    lead_form_title: Optional[str] = None


class ChatbotUpdateRequest(BaseModel):
    name: Optional[str] = None
    theme_color: Optional[str] = None
    secondary_color: Optional[str] = None
    theme_mode: Optional[Literal["light", "dark", "auto"]] = None
    header_style: Optional[Literal["solid", "gradient", "minimal"]] = None
    ui_variant: Optional[Literal["compact", "expanded"]] = None
    icon: Optional[str] = None
    avatar_url: Optional[str] = None
    header_subtitle: Optional[str] = None
    border_radius: Optional[Literal["sharp", "rounded", "pill"]] = None
    font_family: Optional[Literal["system", "inherit", "serif", "mono"]] = None
    show_branding: Optional[bool] = None
    launcher_position: Optional[Literal["bottom-right", "bottom-left"]] = None
    launcher_style: Optional[Literal["icon", "pill"]] = None
    launcher_text: Optional[str] = None
    proactive_greeting_enabled: Optional[bool] = None
    proactive_greeting_message: Optional[str] = None
    proactive_greeting_delay: Optional[int] = Field(default=None, ge=0, le=120)
    auto_open_delay: Optional[int] = Field(default=None, ge=0, le=120)
    tone: Optional[Literal["professional", "friendly", "minimal"]] = None
    welcome_message: Optional[str] = None
    custom_rules: Optional[str] = None
    lead_form_enabled: Optional[bool] = None
    lead_form_fields: Optional[str] = None
    lead_form_title: Optional[str] = None


class ChatbotResponse(BaseModel):
    id: str
    name: str
    theme_color: str
    secondary_color: Optional[str] = "#8f5cf6"
    theme_mode: Optional[str] = "light"
    header_style: Optional[str] = "gradient"
    ui_variant: str
    icon: str
    avatar_url: Optional[str] = None
    header_subtitle: Optional[str] = "Online · Replies instantly"
    border_radius: Optional[str] = "rounded"
    font_family: Optional[str] = "system"
    show_branding: Optional[bool] = True
    branding_unlocked: Optional[bool] = False
    launcher_position: Optional[str] = "bottom-right"
    launcher_style: Optional[str] = "icon"
    launcher_text: Optional[str] = "Chat with us"
    proactive_greeting_enabled: Optional[bool] = False
    proactive_greeting_message: Optional[str] = "👋 Need help? Ask us anything!"
    proactive_greeting_delay: Optional[int] = 5
    auto_open_delay: Optional[int] = 0
    tone: str
    welcome_message: Optional[str]
    custom_rules: Optional[str]
    lead_form_enabled: Optional[bool]
    lead_form_fields: Optional[str]
    lead_form_title: Optional[str]

    class Config:
        from_attributes = True


class FAQCreateRequest(BaseModel):
    question: str
    answer: str


class FAQUpdateRequest(BaseModel):
    question: str
    answer: str


class FAQResponse(BaseModel):
    id: str
    chatbot_id: str
    question: str
    answer: str

    class Config:
        from_attributes = True


from datetime import datetime

class UnansweredQuestionResponse(BaseModel):
    id: str
    chatbot_id: str
    question: str
    ai_response: str
    count: int
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class UnansweredConvertRequest(BaseModel):
    question: Optional[str] = None
    answer: Optional[str] = None




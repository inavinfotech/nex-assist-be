from sqlalchemy import Column, Boolean, Integer, Float, String, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
from app.database import Base

def generate_prefixed_id(prefix: str):
    return lambda: f"{prefix}_{uuid.uuid4().hex[:16]}"


class Company(Base):
    __tablename__ = "companies"

    id = Column(String, primary_key=True, default=generate_prefixed_id("co"))
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)

    # 🔐 Roles
    role = Column(String, default="company_admin")

    industry = Column(String)
    description = Column(Text)
    services = Column(Text)
    products = Column(Text)
    support_email = Column(String)
    working_hours = Column(String)
    allowed_topics = Column(Text)
    restricted_topics = Column(Text)

    credits_balance = Column(Float, default=100.0, nullable=False)
    
    # Limits
    max_chatbots = Column(Integer, default=2)
    max_api_keys_per_chatbot = Column(Integer, default=2)

    created_at = Column(DateTime, default=datetime.utcnow)

    chatbots = relationship("Chatbot", back_populates="company")
    transactions = relationship("Transaction", back_populates="company")
    is_active = Column(Boolean, default=True)


class Chatbot(Base):
    __tablename__ = "chatbots"

    id = Column(String, primary_key=True, default=generate_prefixed_id("bot"))
    company_id = Column(String, ForeignKey("companies.id"), nullable=False)

    # Identity
    name = Column(String, default="NexAssist")

    # UI Customization
    theme_color = Column(String, default="#2563eb")
    ui_variant = Column(String, default="compact")  # compact | expanded
    icon = Column(String, default="default")

    # Personality
    tone = Column(String, default="professional")  # professional | friendly | minimal
    welcome_message = Column(Text, default="Hi! How can I help you?")
    custom_rules = Column(Text, default="")

    # Lead Form Configuration
    lead_form_enabled = Column(Boolean, default=False)
    lead_form_fields = Column(Text, default='["name","email"]')  # JSON list
    lead_form_title = Column(String, default="Before we start, tell us about yourself")

    created_at = Column(DateTime, default=datetime.utcnow)

    company = relationship("Company", back_populates="chatbots")
    api_keys = relationship("APIKey", back_populates="chatbot")
    faqs = relationship("FAQ", back_populates="chatbot", cascade="all, delete-orphan")
    knowledge_sources = relationship("KnowledgeSource", back_populates="chatbot", cascade="all, delete-orphan")
    leads = relationship("Lead", back_populates="chatbot", cascade="all, delete-orphan")


class APIKey(Base):
    __tablename__ = "api_keys"

    id = Column(String, primary_key=True, default=generate_prefixed_id("key"))
    chatbot_id = Column(String, ForeignKey("chatbots.id"), nullable=False)
    key = Column(String, unique=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    chatbot = relationship("Chatbot", back_populates="api_keys")


class UsageLog(Base):
    __tablename__ = "usage_logs"

    id = Column(String, primary_key=True, default=generate_prefixed_id("log"))
    company_id = Column(String, index=True, nullable=False)
    chatbot_id = Column(String, index=True, nullable=False)
    session_id = Column(String, nullable=False)
    messages = Column(Float, default=1.0)
    latency_ms = Column(Integer)
    response_type = Column(String, default="standard")  # standard | faq
    created_at = Column(DateTime, default=datetime.utcnow)


class RateLimit(Base):
    __tablename__ = "rate_limits"

    id = Column(String, primary_key=True, default=generate_prefixed_id("rl"))
    key = Column(String, index=True)  # session_id or company_id
    scope = Column(String, index=True)  # session | company
    count = Column(Integer, default=1)
    window_start = Column(DateTime, default=datetime.utcnow)


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(String, primary_key=True, default=generate_prefixed_id("tx"))
    company_id = Column(String, ForeignKey("companies.id"), nullable=False)
    amount = Column(Integer, nullable=False)
    type = Column(String, default="purchase") # purchase, bonus, deduction
    gateway_ref = Column(String) # Stripe/Razorpay reference
    created_at = Column(DateTime, default=datetime.utcnow)

    company = relationship("Company", back_populates="transactions")


class FAQ(Base):
    __tablename__ = "faqs"

    id = Column(String, primary_key=True, default=generate_prefixed_id("faq"))
    chatbot_id = Column(String, ForeignKey("chatbots.id", ondelete="CASCADE"), nullable=False)
    question = Column(String, nullable=False)
    answer = Column(Text, nullable=False)

    chatbot = relationship("Chatbot", back_populates="faqs")


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String, primary_key=True)
    value = Column(String, nullable=False)


class KnowledgeSource(Base):
    __tablename__ = "knowledge_sources"

    id = Column(String, primary_key=True, default=generate_prefixed_id("ks"))
    chatbot_id = Column(String, ForeignKey("chatbots.id", ondelete="CASCADE"), nullable=False)

    # "url" or "file"
    source_type = Column(String, nullable=False)

    # URL or original filename
    source_ref = Column(String, nullable=False)

    # Stored file path (for uploads)
    file_path = Column(String, nullable=True)

    # Processing status: pending | processing | ready | failed
    status = Column(String, default="pending")
    error_message = Column(Text, nullable=True)

    # Stats
    chunk_count = Column(Integer, default=0)
    char_count = Column(Integer, default=0)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    chatbot = relationship("Chatbot", back_populates="knowledge_sources")


class Lead(Base):
    __tablename__ = "leads"

    id = Column(String, primary_key=True, default=generate_prefixed_id("ld"))
    chatbot_id = Column(String, ForeignKey("chatbots.id", ondelete="CASCADE"), nullable=False)
    company_id = Column(String, ForeignKey("companies.id"), nullable=False)
    session_id = Column(String, nullable=True)

    name = Column(String, nullable=True)
    email = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    company_name = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    chatbot = relationship("Chatbot", back_populates="leads")
    company = relationship("Company")

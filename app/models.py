from sqlalchemy import Column, Boolean, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base

class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)

    # 🔐 Roles
    is_super_admin = Column(Boolean, default=False)

    industry = Column(String)
    description = Column(Text)
    services = Column(Text)
    products = Column(Text)
    support_email = Column(String)
    working_hours = Column(String)
    allowed_topics = Column(Text)
    restricted_topics = Column(Text)

    credits_balance = Column(Integer, default=100, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow)

    chatbots = relationship("Chatbot", back_populates="company")
    is_active = Column(Boolean, default=True)


class Chatbot(Base):
    __tablename__ = "chatbots"

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)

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

    created_at = Column(DateTime, default=datetime.utcnow)

    company = relationship("Company", back_populates="chatbots")
    api_keys = relationship("APIKey", back_populates="chatbot")


class APIKey(Base):
    __tablename__ = "api_keys"

    id = Column(Integer, primary_key=True)
    chatbot_id = Column(Integer, ForeignKey("chatbots.id"), nullable=False)
    key = Column(String, unique=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    chatbot = relationship("Chatbot", back_populates="api_keys")


class UsageLog(Base):
    __tablename__ = "usage_logs"

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, index=True, nullable=False)
    chatbot_id = Column(Integer, index=True, nullable=False)
    session_id = Column(String, nullable=False)
    messages = Column(Integer, default=1)
    latency_ms = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)


class RateLimit(Base):
    __tablename__ = "rate_limits"

    id = Column(Integer, primary_key=True)
    key = Column(String, index=True)  # session_id or company_id
    scope = Column(String, index=True)  # session | company
    count = Column(Integer, default=1)
    window_start = Column(DateTime, default=datetime.utcnow)

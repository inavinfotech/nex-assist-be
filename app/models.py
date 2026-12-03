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

    chatbots = relationship("Chatbot", back_populates="company", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="company", cascade="all, delete-orphan")
    is_active = Column(Boolean, default=True)


class Chatbot(Base):
    __tablename__ = "chatbots"

    id = Column(String, primary_key=True, default=generate_prefixed_id("bot"))
    company_id = Column(String, ForeignKey("companies.id"), nullable=False)

    # Identity
    name = Column(String, default="NexAssist")

    # UI Customization
    theme_color = Column(String, default="#5b62e6")
    secondary_color = Column(String, default="#8f5cf6")
    theme_mode = Column(String, default="light")  # light | dark | auto
    header_style = Column(String, default="gradient")  # solid | gradient | minimal
    ui_variant = Column(String, default="compact")  # compact | expanded
    icon = Column(String, default="default")
    avatar_url = Column(String, nullable=True)
    header_subtitle = Column(String, default="Online · Replies instantly")
    border_radius = Column(String, default="rounded")  # sharp | rounded | pill
    font_family = Column(String, default="system")  # system | inherit | serif | mono
    show_branding = Column(Boolean, default=True)
    branding_unlocked = Column(Boolean, default=False)

    # Launcher & Proactive Engagement
    launcher_position = Column(String, default="bottom-right")  # bottom-right | bottom-left
    launcher_style = Column(String, default="icon")  # icon | pill
    launcher_text = Column(String, default="Chat with us")
    proactive_greeting_enabled = Column(Boolean, default=False)
    proactive_greeting_message = Column(String, default="👋 Need help? Ask us anything!")
    proactive_greeting_delay = Column(Integer, default=5)
    auto_open_delay = Column(Integer, default=0)  # 0 = disabled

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
    api_keys = relationship("APIKey", back_populates="chatbot", cascade="all, delete-orphan")
    faqs = relationship("FAQ", back_populates="chatbot", cascade="all, delete-orphan")
    knowledge_sources = relationship("KnowledgeSource", back_populates="chatbot", cascade="all, delete-orphan")
    leads = relationship("Lead", back_populates="chatbot", cascade="all, delete-orphan")
    unanswered_questions = relationship("UnansweredQuestion", back_populates="chatbot", cascade="all, delete-orphan")


class APIKey(Base):
    __tablename__ = "api_keys"

    id = Column(String, primary_key=True, default=generate_prefixed_id("key"))
    chatbot_id = Column(String, ForeignKey("chatbots.id", ondelete="CASCADE"), nullable=False)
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


class UnansweredQuestion(Base):
    __tablename__ = "unanswered_questions"

    id = Column(String, primary_key=True, default=generate_prefixed_id("uq"))
    chatbot_id = Column(String, ForeignKey("chatbots.id", ondelete="CASCADE"), nullable=False)
    question = Column(String, nullable=False)
    ai_response = Column(Text, nullable=False)
    count = Column(Integer, default=1, nullable=False)
    status = Column(String, default="pending", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    chatbot = relationship("Chatbot", back_populates="unanswered_questions")


class PaymentRecord(Base):
    __tablename__ = "payment_records"

    id = Column(String, primary_key=True, default=generate_prefixed_id("pay"))
    company_id = Column(String, ForeignKey("companies.id"), nullable=False)

    # What was purchased
    credits_purchased = Column(Integer, nullable=False)
    purpose = Column(String, default="credit_purchase")

    # Pricing breakdown
    base_amount = Column(Integer, nullable=False)       # Before any discounts (paise)
    volume_discount = Column(Integer, default=0)        # Volume discount amount (paise)
    coupon_discount = Column(Integer, default=0)        # Coupon discount amount (paise)
    gst_rate = Column(Integer, default=18)              # GST percentage (e.g. 18)
    gst_amount = Column(Integer, default=0)             # GST amount in paise
    final_amount = Column(Integer, nullable=False)      # What user actually paid (paise)
    currency = Column(String, default="INR")

    # Razorpay references
    razorpay_order_id = Column(String, unique=True, index=True, nullable=True)
    razorpay_payment_id = Column(String, nullable=True)

    # Coupon
    coupon_code = Column(String, nullable=True)

    # Status: pending, paid, failed, cancelled
    status = Column(String, default="pending")

    created_at = Column(DateTime, default=datetime.utcnow)
    paid_at = Column(DateTime, nullable=True)

    company = relationship("Company", backref="payment_records")


class Coupon(Base):
    __tablename__ = "coupons"

    id = Column(String, primary_key=True, default=generate_prefixed_id("cpn"))
    code = Column(String, unique=True, index=True, nullable=False)
    description = Column(String, nullable=True)
    discount_type = Column(String, nullable=False)       # "percentage" | "flat"
    discount_value = Column(Integer, nullable=False)      # 20 (%) or 20000 (paise)
    max_discount_amount = Column(Integer, nullable=True)  # Cap for % (paise)
    min_order_amount = Column(Integer, default=0)         # Min order (paise)
    max_uses = Column(Integer, nullable=True)             # NULL = unlimited
    max_uses_per_user = Column(Integer, default=1)
    current_uses = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    valid_from = Column(DateTime, default=datetime.utcnow)
    valid_until = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    usages = relationship("CouponUsage", back_populates="coupon", cascade="all, delete-orphan")


class CouponUsage(Base):
    __tablename__ = "coupon_usages"

    id = Column(String, primary_key=True, default=generate_prefixed_id("cu"))
    coupon_id = Column(String, ForeignKey("coupons.id"), nullable=False)
    company_id = Column(String, ForeignKey("companies.id"), nullable=False)
    payment_record_id = Column(String, ForeignKey("payment_records.id"), nullable=True)
    discount_applied = Column(Integer, nullable=False)
    used_at = Column(DateTime, default=datetime.utcnow)

    coupon = relationship("Coupon", back_populates="usages")
    company = relationship("Company")


class ChatSession(Base):
    __tablename__ = "sessions"

    id = Column(String, primary_key=True)
    company_id = Column(String, ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False)
    chatbot_id = Column(String, ForeignKey("chatbots.id", ondelete="SET NULL"), index=True, nullable=True)
    lead_id = Column(String, ForeignKey("leads.id", ondelete="SET NULL"), index=True, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    messages = relationship("Message", back_populates="session", cascade="all, delete-orphan")
    chatbot = relationship("Chatbot")
    lead = relationship("Lead", foreign_keys=[lead_id])


class Message(Base):
    __tablename__ = "messages"

    id = Column(String, primary_key=True, default=generate_prefixed_id("msg"))
    company_id = Column(String, ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False)
    session_id = Column(String, ForeignKey("sessions.id", ondelete="CASCADE"), index=True, nullable=False)
    sender = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    session = relationship("ChatSession", back_populates="messages")


from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.orm import declarative_base
from datetime import datetime
import uuid

TenantBase = declarative_base()

def generate_prefixed_id(prefix: str):
    return lambda: f"{prefix}_{uuid.uuid4().hex[:16]}"


class Session(TenantBase):
    __tablename__ = "sessions"

    id = Column(String, primary_key=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class Message(TenantBase):
    __tablename__ = "messages"

    id = Column(String, primary_key=True, default=generate_prefixed_id("msg"))
    session_id = Column(String, nullable=False)
    sender = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

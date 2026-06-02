"""Pydantic schemas for Knowledge Source management."""
from pydantic import BaseModel, HttpUrl
from datetime import datetime


class KnowledgeURLRequest(BaseModel):
    url: HttpUrl


class KnowledgeSourceResponse(BaseModel):
    id: int
    source_type: str
    source_ref: str
    status: str
    error_message: str | None = None
    chunk_count: int
    char_count: int
    created_at: datetime

    class Config:
        from_attributes = True


class KnowledgeStatsResponse(BaseModel):
    total_sources: int
    total_chunks: int
    total_chars: int
    ready_count: int
    processing_count: int
    failed_count: int

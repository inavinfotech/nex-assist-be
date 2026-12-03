"""
Admin Knowledge Base management endpoints.
Allows company admins to add URLs and upload documents for RAG ingestion.
"""
import os
import shutil
from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile, File, BackgroundTasks, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional

from app.dependencies.database import get_db
from app.dependencies.auth import get_current_company
from app.models import Chatbot, Company, KnowledgeSource, UsageLog
from app.utils.settings import get_setting
from app.utils.pagination import paginate_query
from app.schemas.knowledge import (
    KnowledgeURLRequest,
    KnowledgeSourceResponse,
    KnowledgeStatsResponse,
)
from app.services.rag.ingestion import ingest_source
from app.services.rag.vector_store import delete_source_chunks, delete_collection
from app.services.rag.parser import SUPPORTED_EXTENSIONS
from app.config import settings
from app.utils.logger import get_logger

logger = get_logger("nexassist.routers.knowledge")

router = APIRouter(prefix="/admin/chatbots", tags=["Admin Knowledge Base"])

# Maximum number of knowledge sources per chatbot
MAX_SOURCES_PER_CHATBOT = 50


def _get_chatbot_or_404(chatbot_id: str, company_id: str, db: Session) -> Chatbot:
    """Helper to verify chatbot ownership."""
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company or not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Company account is inactive.",
        )

    chatbot = (
        db.query(Chatbot)
        .filter(Chatbot.id == chatbot_id, Chatbot.company_id == company_id)
        .first()
    )
    if not chatbot:
        raise HTTPException(status_code=404, detail="Chatbot not found")
    return chatbot


# ---------------------------
# GET /admin/chatbots/{id}/knowledge
# ---------------------------
@router.get("/{chatbot_id}/knowledge", response_model=List[KnowledgeSourceResponse])
def list_knowledge_sources(
    chatbot_id: str,
    response: Response,
    limit: Optional[int] = None,
    offset: int = 0,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    """List all knowledge sources for a chatbot."""
    _get_chatbot_or_404(chatbot_id, company_id, db)

    return paginate_query(
        db.query(KnowledgeSource)
        .filter(KnowledgeSource.chatbot_id == chatbot_id)
        .order_by(KnowledgeSource.created_at.desc()),
        response,
        limit=limit,
        offset=offset,
    )


# ---------------------------
# GET /admin/chatbots/{id}/knowledge/stats
# ---------------------------
@router.get("/{chatbot_id}/knowledge/stats", response_model=KnowledgeStatsResponse)
def get_knowledge_stats(
    chatbot_id: str,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    """Get aggregated stats for a chatbot's knowledge base."""
    _get_chatbot_or_404(chatbot_id, company_id, db)

    sources = (
        db.query(KnowledgeSource)
        .filter(KnowledgeSource.chatbot_id == chatbot_id)
        .all()
    )

    return KnowledgeStatsResponse(
        total_sources=len(sources),
        total_chunks=sum(s.chunk_count or 0 for s in sources),
        total_chars=sum(s.char_count or 0 for s in sources),
        ready_count=sum(1 for s in sources if s.status == "ready"),
        processing_count=sum(1 for s in sources if s.status == "processing"),
        failed_count=sum(1 for s in sources if s.status == "failed"),
    )


# ---------------------------
# POST /admin/chatbots/{id}/knowledge/url
# ---------------------------
@router.post(
    "/{chatbot_id}/knowledge/url",
    response_model=KnowledgeSourceResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_knowledge_url(
    chatbot_id: str,
    payload: KnowledgeURLRequest,
    background_tasks: BackgroundTasks,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    """Add a website URL for scraping and RAG ingestion."""
    _get_chatbot_or_404(chatbot_id, company_id, db)

    # Check source limit
    current_count = (
        db.query(KnowledgeSource)
        .filter(KnowledgeSource.chatbot_id == chatbot_id)
        .count()
    )
    if current_count >= MAX_SOURCES_PER_CHATBOT:
        raise HTTPException(
            status_code=400,
            detail=f"Knowledge source limit reached (max {MAX_SOURCES_PER_CHATBOT}).",
        )

    # Check for duplicate URL
    existing = (
        db.query(KnowledgeSource)
        .filter(
            KnowledgeSource.chatbot_id == chatbot_id,
            KnowledgeSource.source_type == "url",
            KnowledgeSource.source_ref == str(payload.url),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="This URL has already been added.")

    # Check and deduct credits for URL ingestion
    credits_per_url = float(get_setting(db, "credits_per_url", "2.0"))
    company = db.query(Company).filter(Company.id == company_id).first()
    if credits_per_url > 0 and company.credits_balance < credits_per_url:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Insufficient credits. URL ingestion costs {credits_per_url} credits."
        )

    source = KnowledgeSource(
        chatbot_id=chatbot_id,
        source_type="url",
        source_ref=str(payload.url),
        status="pending",
    )
    db.add(source)
    db.flush()
    
    # Deduct credits
    if credits_per_url > 0:
        company.credits_balance -= credits_per_url
        if company.credits_balance < 0:
            company.credits_balance = 0.0
        usage = UsageLog(
            company_id=company_id,
            chatbot_id=chatbot_id,
            session_id=f"url_{source.id}",
            messages=credits_per_url,
            response_type="url"
        )
        db.add(usage)
        
    db.commit()
    db.refresh(source)

    # Process in background
    background_tasks.add_task(ingest_source, source.id)
    logger.info(f"Queued URL ingestion: {payload.url} → source {source.id}")

    return source


# ---------------------------
# POST /admin/chatbots/{id}/knowledge/upload
# ---------------------------
@router.post(
    "/{chatbot_id}/knowledge/upload",
    response_model=KnowledgeSourceResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_knowledge_file(
    chatbot_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    """Upload a document (PDF, DOCX, TXT) for RAG ingestion."""
    chatbot = _get_chatbot_or_404(chatbot_id, company_id, db)

    # Check source limit
    current_count = (
        db.query(KnowledgeSource)
        .filter(KnowledgeSource.chatbot_id == chatbot_id)
        .count()
    )
    if current_count >= MAX_SOURCES_PER_CHATBOT:
        raise HTTPException(
            status_code=400,
            detail=f"Knowledge source limit reached (max {MAX_SOURCES_PER_CHATBOT}).",
        )

    # Validate file extension
    filename = file.filename or "unknown"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Supported: {', '.join(SUPPORTED_EXTENSIONS)}",
        )

    # Read file and check size
    file_content = file.file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(file_content) > max_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"File too large. Maximum size: {settings.MAX_UPLOAD_SIZE_MB}MB",
        )

    # Check and deduct credits for document upload
    credits_per_upload = float(get_setting(db, "credits_per_upload", "5.0"))
    company = db.query(Company).filter(Company.id == company_id).first()
    if credits_per_upload > 0 and company.credits_balance < credits_per_upload:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Insufficient credits. Document upload costs {credits_per_upload} credits."
        )

    # Save file to disk
    upload_dir = os.path.join(settings.UPLOADS_FOLDER, str(company_id), str(chatbot_id))
    os.makedirs(upload_dir, exist_ok=True)

    # Create a unique filename
    import uuid
    safe_name = f"{uuid.uuid4().hex[:8]}_{filename}"
    file_path = os.path.join(upload_dir, safe_name)

    with open(file_path, "wb") as f:
        f.write(file_content)

    logger.info(f"Saved upload: {file_path} ({len(file_content)} bytes)")

    source = KnowledgeSource(
        chatbot_id=chatbot_id,
        source_type="file",
        source_ref=filename,
        file_path=file_path,
        status="pending",
    )
    db.add(source)
    db.flush()

    # Deduct credits
    if credits_per_upload > 0:
        company.credits_balance -= credits_per_upload
        if company.credits_balance < 0:
            company.credits_balance = 0.0
        usage = UsageLog(
            company_id=company_id,
            chatbot_id=chatbot_id,
            session_id=f"upload_{source.id}",
            messages=credits_per_upload,
            response_type="upload"
        )
        db.add(usage)

    db.commit()
    db.refresh(source)

    # Process in background
    background_tasks.add_task(ingest_source, source.id)
    logger.info(f"Queued file ingestion: {filename} → source {source.id}")

    return source


# ---------------------------
# DELETE /admin/chatbots/{id}/knowledge/{source_id}
# ---------------------------
@router.delete("/{chatbot_id}/knowledge/{source_id}")
def delete_knowledge_source(
    chatbot_id: str,
    source_id: str,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    """Delete a knowledge source and its vector chunks."""
    _get_chatbot_or_404(chatbot_id, company_id, db)

    source = (
        db.query(KnowledgeSource)
        .filter(
            KnowledgeSource.id == source_id,
            KnowledgeSource.chatbot_id == chatbot_id,
        )
        .first()
    )
    if not source:
        raise HTTPException(status_code=404, detail="Knowledge source not found")

    # Delete vector chunks from ChromaDB
    delete_source_chunks(chatbot_id, source_id)

    # Delete uploaded file from disk
    if source.file_path and os.path.exists(source.file_path):
        try:
            os.remove(source.file_path)
        except OSError:
            pass

    db.delete(source)
    db.commit()

    logger.info(f"Deleted knowledge source {source_id} from chatbot {chatbot_id}")
    return {"status": "deleted"}


# ---------------------------
# POST /admin/chatbots/{id}/knowledge/{source_id}/reprocess
# ---------------------------
@router.post("/{chatbot_id}/knowledge/{source_id}/reprocess", response_model=KnowledgeSourceResponse)
def reprocess_knowledge_source(
    chatbot_id: str,
    source_id: str,
    background_tasks: BackgroundTasks,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db),
):
    """Re-process a failed knowledge source."""
    _get_chatbot_or_404(chatbot_id, company_id, db)

    source = (
        db.query(KnowledgeSource)
        .filter(
            KnowledgeSource.id == source_id,
            KnowledgeSource.chatbot_id == chatbot_id,
        )
        .first()
    )
    if not source:
        raise HTTPException(status_code=404, detail="Knowledge source not found")

    if source.status == "processing":
        raise HTTPException(status_code=400, detail="Source is already being processed")

    # Clear old chunks before re-processing
    delete_source_chunks(chatbot_id, source_id)

    # Reset status
    source.status = "pending"
    source.error_message = None
    source.chunk_count = 0
    source.char_count = 0
    db.commit()
    db.refresh(source)

    # Re-process in background
    background_tasks.add_task(ingest_source, source.id)
    logger.info(f"Queued reprocessing for source {source_id}")

    return source

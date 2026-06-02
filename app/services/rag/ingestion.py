"""
RAG ingestion orchestration pipeline.
Coordinates: extract text → chunk → embed → store in ChromaDB.
Designed to run inside FastAPI BackgroundTasks.
"""
from sqlalchemy.orm import Session as DBSession
from app.models import KnowledgeSource
from app.services.rag.chunker import chunk_text
from app.services.rag.embeddings import generate_embeddings_batch
from app.services.rag.vector_store import get_collection
from app.services.rag.scraper import scrape_url
from app.services.rag.parser import parse_file
from app.utils.logger import get_logger
from app.database import SessionLocal

logger = get_logger("nexassist.rag.ingestion")


def ingest_source(source_id: int):
    """
    Process a knowledge source end-to-end.
    Creates its own DB session since this runs in a background thread.
    
    Pipeline: extract text → chunk → generate embeddings → store in ChromaDB
    """
    db: DBSession = SessionLocal()

    try:
        source = db.query(KnowledgeSource).filter(KnowledgeSource.id == source_id).first()
        if not source:
            logger.error(f"Knowledge source {source_id} not found")
            return

        source.status = "processing"
        source.error_message = None
        db.commit()

        # 1. Extract text based on source type
        if source.source_type == "url":
            text = scrape_url(source.source_ref)
        elif source.source_type == "file":
            text = parse_file(source.file_path)
        else:
            raise ValueError(f"Unknown source type: {source.source_type}")

        if not text or len(text.strip()) < 20:
            raise ValueError("Extracted text is too short or empty (minimum 20 characters)")

        # 2. Split into chunks
        chunks = chunk_text(text)
        if not chunks:
            raise ValueError("Text splitting produced no chunks")

        logger.info(f"Source {source_id}: {len(text)} chars → {len(chunks)} chunks")

        # 3. Generate embeddings (batched)
        all_embeddings = generate_embeddings_batch(chunks)

        # 4. Store in ChromaDB
        collection = get_collection(source.chatbot_id)

        ids = [f"src_{source.id}_chunk_{i}" for i in range(len(chunks))]
        metadatas = [
            {
                "source_id": source.id,
                "source_type": source.source_type,
                "source_ref": source.source_ref,
                "chunk_index": i,
            }
            for i in range(len(chunks))
        ]

        collection.add(
            documents=chunks,
            embeddings=all_embeddings,
            ids=ids,
            metadatas=metadatas,
        )

        # 5. Mark as ready
        source.status = "ready"
        source.chunk_count = len(chunks)
        source.char_count = len(text)
        db.commit()

        logger.info(
            f"✅ Ingested source {source_id} ({source.source_type}): "
            f"{len(chunks)} chunks, {len(text)} chars"
        )

    except Exception as e:
        logger.error(f"❌ Ingestion failed for source {source_id}: {e}")
        try:
            source = db.query(KnowledgeSource).filter(KnowledgeSource.id == source_id).first()
            if source:
                source.status = "failed"
                source.error_message = str(e)[:500]
                db.commit()
        except Exception:
            db.rollback()

    finally:
        db.close()

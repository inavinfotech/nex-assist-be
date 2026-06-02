"""
OpenAI embedding generation for RAG pipeline.
Reuses the existing OPENAI_API_KEY from config.
"""
from openai import OpenAI
import os
from app.config import settings
from app.utils.logger import get_logger

logger = get_logger("nexassist.rag.embeddings")

_client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def generate_embedding(text: str) -> list[float]:
    """Generate a single embedding vector for the given text."""
    response = _client.embeddings.create(
        input=[text],
        model=settings.EMBEDDING_MODEL,
    )
    return response.data[0].embedding


def generate_embeddings_batch(texts: list[str]) -> list[list[float]]:
    """
    Generate embeddings for a batch of texts.
    OpenAI supports up to ~8191 tokens per input and batches of up to 2048.
    We cap at 100 per call for safety.
    """
    if not texts:
        return []

    all_embeddings = []
    batch_size = 100

    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        response = _client.embeddings.create(
            input=batch,
            model=settings.EMBEDDING_MODEL,
        )
        all_embeddings.extend([item.embedding for item in response.data])
        logger.debug(f"Embedded batch {i // batch_size + 1}: {len(batch)} texts")

    return all_embeddings

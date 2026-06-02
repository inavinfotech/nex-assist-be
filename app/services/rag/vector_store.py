"""
ChromaDB vector store management.
Each chatbot gets its own isolated collection for knowledge storage.
"""
import threading
import chromadb
from app.config import settings
from app.utils.logger import get_logger

logger = get_logger("nexassist.rag.vector_store")

_client = None
_client_lock = threading.Lock()


def get_chroma_client():
    """Get or create the singleton ChromaDB persistent client."""
    global _client
    if _client is None:
        with _client_lock:
            if _client is None:
                _client = chromadb.PersistentClient(path=settings.CHROMA_DB_FOLDER)
                logger.info(f"ChromaDB initialized at {settings.CHROMA_DB_FOLDER}")
    return _client


def get_collection(chatbot_id: str):
    """Get or create a ChromaDB collection for a specific chatbot."""
    client = get_chroma_client()
    return client.get_or_create_collection(
        name=f"chatbot_{chatbot_id}",
        metadata={"hnsw:space": "cosine"},
    )


def delete_collection(chatbot_id: str):
    """Delete the entire vector collection for a chatbot."""
    client = get_chroma_client()
    try:
        client.delete_collection(name=f"chatbot_{chatbot_id}")
        logger.info(f"Deleted collection for chatbot {chatbot_id}")
    except ValueError:
        pass


def delete_source_chunks(chatbot_id: str, source_id: str):
    """Remove all vector chunks belonging to a specific knowledge source."""
    collection = get_collection(chatbot_id)
    try:
        collection.delete(where={"source_id": source_id})
        logger.info(f"Deleted chunks for source {source_id} in chatbot {chatbot_id}")
    except Exception as e:
        logger.warning(f"Could not delete chunks for source {source_id}: {e}")


def query_knowledge(
    chatbot_id: str,
    query_embedding: list[float],
    top_k: int = 5,
) -> list[str]:
    """Query the vector store for the most relevant chunks."""
    collection = get_collection(chatbot_id)

    count = collection.count()
    if count == 0:
        return []

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, count),
        include=["documents", "metadatas"],
    )

    return results["documents"][0] if results["documents"] else []

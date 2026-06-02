"""
Text chunking for RAG pipeline.
Uses LangChain's RecursiveCharacterTextSplitter for intelligent splitting.
"""
from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.config import settings


def chunk_text(text: str) -> list[str]:
    """
    Split text into overlapping chunks suitable for embedding.
    Uses recursive splitting that tries to keep paragraphs/sentences intact.
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.RAG_CHUNK_SIZE,
        chunk_overlap=settings.RAG_CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", ", ", " ", ""],
        length_function=len,
    )
    return splitter.split_text(text)

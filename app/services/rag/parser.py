"""
Document parser for RAG pipeline.
Supports PDF, DOCX, and TXT file formats.
"""
import os
from PyPDF2 import PdfReader
from docx import Document
from app.utils.logger import get_logger

logger = get_logger("nexassist.rag.parser")

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


def parse_file(file_path: str) -> str:
    """
    Parse a document file and return its text content.
    Supports: .pdf, .docx, .txt
    """
    ext = os.path.splitext(file_path)[1].lower()

    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {ext}. Supported: {SUPPORTED_EXTENSIONS}")

    logger.info(f"Parsing file: {file_path} (type: {ext})")

    if ext == ".pdf":
        text = _parse_pdf(file_path)
    elif ext == ".docx":
        text = _parse_docx(file_path)
    else:
        text = _parse_txt(file_path)

    logger.info(f"Parsed {len(text)} chars from {os.path.basename(file_path)}")
    return text


def _parse_pdf(path: str) -> str:
    """Extract text from all pages of a PDF."""
    reader = PdfReader(path)
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text.strip())
    return "\n\n".join(pages)


def _parse_docx(path: str) -> str:
    """Extract text from all paragraphs of a DOCX file."""
    doc = Document(path)
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    return "\n\n".join(paragraphs)


def _parse_txt(path: str) -> str:
    """Read plain text file."""
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()

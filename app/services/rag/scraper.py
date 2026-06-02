"""
Website content scraper for RAG pipeline.
Fetches a URL, strips HTML noise, and returns clean text.
"""
import httpx
from bs4 import BeautifulSoup
from app.utils.logger import get_logger

logger = get_logger("nexassist.rag.scraper")

# Tags that typically contain noise rather than useful content
NOISE_TAGS = [
    "script", "style", "nav", "footer", "header",
    "aside", "form", "noscript", "iframe", "svg",
]


def scrape_url(url: str) -> str:
    """
    Scrape a single URL and return clean text content.
    Synchronous version using httpx (works fine inside FastAPI BackgroundTasks).
    """
    logger.info(f"Scraping URL: {url}")

    with httpx.Client(timeout=30, follow_redirects=True) as client:
        resp = client.get(
            str(url),
            headers={
                "User-Agent": "NexAssist-Bot/1.0 (Knowledge Ingestion)",
                "Accept": "text/html,application/xhtml+xml",
            },
        )
        resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    # Remove noise elements
    for tag in soup(NOISE_TAGS):
        tag.decompose()

    # Extract text with newline separators
    text = soup.get_text(separator="\n", strip=True)

    # Collapse excessive whitespace
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    clean_text = "\n".join(lines)

    logger.info(f"Scraped {len(clean_text)} chars from {url}")
    return clean_text

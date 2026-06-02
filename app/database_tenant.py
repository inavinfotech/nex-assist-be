from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models_tenant import TenantBase
import os
import threading

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TENANT_DB_DIR = os.path.join(BASE_DIR, os.getenv("TENANT_DATABASE_FOLDER"))

os.makedirs(TENANT_DB_DIR, exist_ok=True)

# Cache engines to avoid recreating them on every request
_engine_cache = {}
_cache_lock = threading.Lock()


def _get_or_create_engine(company_id: int):
    """Get a cached engine or create a new one for the given company."""
    if company_id in _engine_cache:
        return _engine_cache[company_id]

    with _cache_lock:
        # Double-check after acquiring lock
        if company_id in _engine_cache:
            return _engine_cache[company_id]

        db_path = os.path.join(TENANT_DB_DIR, f"company_{company_id}.db")
        engine = create_engine(
            f"sqlite:///{db_path}",
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
        )

        # Only run create_all once per engine (on first creation)
        TenantBase.metadata.create_all(bind=engine)
        _engine_cache[company_id] = engine
        return engine


def get_tenant_db(company_id: int):
    engine = _get_or_create_engine(company_id)
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()

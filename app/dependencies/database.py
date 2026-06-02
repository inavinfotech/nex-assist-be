from app.database import SessionLocal


def get_db():
    """Shared database session dependency for all routers."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

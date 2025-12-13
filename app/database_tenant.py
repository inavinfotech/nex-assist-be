from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models_tenant import TenantBase
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TENANT_DB_DIR = os.path.join(BASE_DIR, "NexaDB", "tenants")

os.makedirs(TENANT_DB_DIR, exist_ok=True)

def get_tenant_db(company_id: int):
    db_path = os.path.join(TENANT_DB_DIR, f"company_{company_id}.db")

    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False}
    )

    TenantBase.metadata.create_all(bind=engine)

    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()

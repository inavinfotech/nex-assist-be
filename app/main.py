from dotenv import load_dotenv
load_dotenv()

import json
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from app.database import engine, SessionLocal
from app import models
from app.config import settings
from app.utils.security import hash_password
from app.utils.logger import get_logger
from app.routers import (
    auth,
    chat,
    admin_company,
    admin_chatbot,
    widget_chat,
    widget_config,
    admin_credits,
    admin_usage,
    super_admin,
    billing,
    admin_knowledge,
    admin_leads,
    widget_lead,
    admin_coupons,
    admin_conversations,
)

logger = get_logger("nexassist.main")

from sqlalchemy import inspect, text

models.Base.metadata.create_all(bind=engine)


def _ensure_column(table_name: str, column_name: str, ddl_sql: str):
    inspector = inspect(engine)
    existing_cols = {col["name"] for col in inspector.get_columns(table_name)}
    if column_name not in existing_cols:
        with engine.begin() as conn:
            conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl_sql}"))


_bool_default_false = "0" if settings.DATABASE_URL.startswith("sqlite") else "FALSE"
_bool_default_true = "1" if settings.DATABASE_URL.startswith("sqlite") else "TRUE"
_ensure_column("usage_logs", "response_type", "VARCHAR DEFAULT 'standard'")
_ensure_column("chatbots", "lead_form_enabled", f"BOOLEAN DEFAULT {_bool_default_false}")
_ensure_column("chatbots", "lead_form_fields", "TEXT DEFAULT '[\"name\",\"email\"]'")
_ensure_column("chatbots", "lead_form_title", "VARCHAR DEFAULT 'Before we start, tell us about yourself'")
_ensure_column("chatbots", "secondary_color", "VARCHAR DEFAULT '#8f5cf6'")
_ensure_column("chatbots", "theme_mode", "VARCHAR DEFAULT 'light'")
_ensure_column("chatbots", "header_style", "VARCHAR DEFAULT 'gradient'")
_ensure_column("chatbots", "avatar_url", "VARCHAR")
_ensure_column("chatbots", "header_subtitle", "VARCHAR DEFAULT 'Online · Replies instantly'")
_ensure_column("chatbots", "border_radius", "VARCHAR DEFAULT 'rounded'")
_ensure_column("chatbots", "font_family", "VARCHAR DEFAULT 'system'")
_ensure_column("chatbots", "show_branding", f"BOOLEAN DEFAULT {_bool_default_true}")
_ensure_column("chatbots", "branding_unlocked", f"BOOLEAN DEFAULT {_bool_default_false}")
_ensure_column("chatbots", "launcher_position", "VARCHAR DEFAULT 'bottom-right'")
_ensure_column("chatbots", "launcher_style", "VARCHAR DEFAULT 'icon'")
_ensure_column("chatbots", "launcher_text", "VARCHAR DEFAULT 'Chat with us'")
_ensure_column("chatbots", "proactive_greeting_enabled", f"BOOLEAN DEFAULT {_bool_default_false}")
_ensure_column("chatbots", "proactive_greeting_message", "VARCHAR DEFAULT '👋 Need help? Ask us anything!'")
_ensure_column("chatbots", "proactive_greeting_delay", "INTEGER DEFAULT 5")
_ensure_column("chatbots", "auto_open_delay", "INTEGER DEFAULT 0")
_ensure_column("payment_records", "gst_rate", "INTEGER DEFAULT 18")
_ensure_column("payment_records", "gst_amount", "INTEGER DEFAULT 0")
_ensure_column("sessions", "chatbot_id", "VARCHAR")
_ensure_column("sessions", "lead_id", "VARCHAR")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Check and create superuser
    db = SessionLocal()
    try:
        super_admin_email = settings.SUPER_ADMIN_EMAIL
        # Check if super admin exists
        super_admin = db.query(models.Company).filter(models.Company.email == super_admin_email).first()
        
        if not super_admin:
            logger.info(f"Creating superuser: {super_admin_email}")
            super_admin = models.Company(
                name="Super Admin",
                email=super_admin_email,
                password_hash=hash_password(settings.SUPER_ADMIN_PASSWORD),
                role="super_admin",
                is_active=True
            )
            db.add(super_admin)
            db.commit()
            logger.info("Superuser created successfully")
        else:
            # Optional: Update password if needed, or just log
            logger.info("Superuser already exists")


    except Exception as e:
        logger.error(f"Error checking/creating superuser or plans: {e}")
    finally:
        db.close()
    
    yield
    # Shutdown logic here

app = FastAPI(
    title="NexaBot SaaS API", 
    docs_url=None if settings.ENVIRONMENT == "production" else "/docs",
    lifespan=lifespan
)

# Global Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled error: {request.method} {request.url} - {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Internal Server Error"},
    )

# Routers
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(admin_company.router)
app.include_router(admin_chatbot.router)
app.include_router(widget_chat.router)
app.include_router(widget_config.router)
app.include_router(admin_credits.router)
app.include_router(admin_usage.router)
app.include_router(super_admin.router)
app.include_router(billing.router)
app.include_router(admin_knowledge.router)
app.include_router(admin_leads.router)
app.include_router(widget_lead.router)
app.include_router(admin_coupons.router)
app.include_router(admin_conversations.router)

# CORS
origins = json.loads(settings.ALLOWED_ORIGINS)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Total-Count"],
)

@app.get("/")
def root():
    return {"status": "NexaBot backend running", "env": settings.ENVIRONMENT}

# Test route for verification (Safe to leave as it just raises error)
@app.get("/_debug/force_error")
def force_error():
    if settings.ENVIRONMENT != "development":
         return {"detail": "Disabled"}
    raise ValueError("Forced verification error")
# Trigger reload

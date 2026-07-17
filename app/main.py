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
)

logger = get_logger("nexassist.main")

models.Base.metadata.create_all(bind=engine)

# Ensure usage_logs table has response_type column
try:
    from sqlalchemy import text
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE usage_logs ADD COLUMN response_type VARCHAR DEFAULT 'standard'"))
except Exception:
    pass

# Ensure chatbots table has lead form columns
try:
    from sqlalchemy import text as _text
    with engine.begin() as conn:
        conn.execute(_text("ALTER TABLE chatbots ADD COLUMN lead_form_enabled BOOLEAN DEFAULT 0"))
except Exception:
    pass

try:
    with engine.begin() as conn:
        conn.execute(_text("ALTER TABLE chatbots ADD COLUMN lead_form_fields TEXT DEFAULT '[\"name\",\"email\"]'"))
except Exception:
    pass

try:
    with engine.begin() as conn:
        conn.execute(_text("ALTER TABLE chatbots ADD COLUMN lead_form_title VARCHAR DEFAULT 'Before we start, tell us about yourself'"))
except Exception:
    pass

# Ensure payment_records has GST columns
try:
    from sqlalchemy import text as _text
    with engine.begin() as conn:
        conn.execute(_text("ALTER TABLE payment_records ADD COLUMN gst_rate INTEGER DEFAULT 18"))
except Exception:
    pass

try:
    from sqlalchemy import text as _text
    with engine.begin() as conn:
        conn.execute(_text("ALTER TABLE payment_records ADD COLUMN gst_amount INTEGER DEFAULT 0"))
except Exception:
    pass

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

# CORS
origins = json.loads(settings.ALLOWED_ORIGINS)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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

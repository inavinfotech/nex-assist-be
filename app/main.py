from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.database import engine
from app import models
from app.routers import (
    auth,
    chat,
    admin_company,
    admin_chatbot,
    widget_chat,
    widget_config,
)
from app.routers import admin_credits
from app.routers import admin_usage
from app.routers import super_admin


models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="NexaBot SaaS API")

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


# ✅ FIXED CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175", 
        "*"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {"status": "NexaBot backend running"}

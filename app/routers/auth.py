from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.dependencies.database import get_db
from app.models import Company, Chatbot, APIKey, Transaction
from app.schemas.auth import SignupRequest, LoginRequest, TokenResponse
from app.utils.security import hash_password, verify_password, create_access_token
from app.utils.api_key import generate_api_key
from app.database_tenant import get_tenant_db

router = APIRouter(prefix="/auth", tags=["Auth"])

from app.config import settings

@router.post("/signup", response_model=TokenResponse)
def signup(data: SignupRequest, db: Session = Depends(get_db)):
    if data.email == settings.SUPER_ADMIN_EMAIL:
        raise HTTPException(status_code=400, detail="Cannot register as super admin")

    if db.query(Company).filter(Company.email == data.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    company = Company(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password),
        is_active=True
    )
    db.add(company)
    db.commit()
    db.refresh(company)

    chatbot = Chatbot(company_id=company.id)
    db.add(chatbot)
    db.commit()
    db.refresh(chatbot)

    api_key = APIKey(
        chatbot_id=chatbot.id,
        key=generate_api_key()
    )
    db.add(api_key)
    db.commit()

    # Assign initial signup bonus transaction
    tx = Transaction(
        company_id=company.id,
        amount=100,
        type="bonus",
        gateway_ref="INITIAL_SIGNUP"
    )
    db.add(tx)
    
    # Set default limits directly (2 chatbots, 2 API keys per chatbot)
    company.max_chatbots = 2
    company.max_api_keys_per_chatbot = 2
    db.commit()

    # Initialize tenant database
    get_tenant_db(company.id)

    token = create_access_token({
        "company_id": company.id,
        "role": "company_admin"
    })
    return {"access_token": token}

@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    # Authenticate against DB (Super Admin is now in DB)
    company = db.query(Company).filter(Company.email == data.email).first()
    if not company or not verify_password(data.password, company.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    # Determine role (default to company_admin if not set)
    role = company.role if company.role else "company_admin"

    token = create_access_token({
        "company_id": company.id,
        "role": role
    })
    return {"access_token": token}

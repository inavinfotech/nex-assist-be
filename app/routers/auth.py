from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import Company, Chatbot, APIKey
from app.schemas.auth import SignupRequest, LoginRequest, TokenResponse
from app.utils.security import hash_password, verify_password, create_access_token
from app.utils.api_key import generate_api_key

router = APIRouter(prefix="/auth", tags=["Auth"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("/signup", response_model=TokenResponse)
def signup(data: SignupRequest, db: Session = Depends(get_db)):
    if db.query(Company).filter(Company.email == data.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    company = Company(
        name=data.name,
        email=data.email,
        password_hash=hash_password(data.password)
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

    token = create_access_token({
        "company_id": company.id,
        "role": "super_admin" if company.is_super_admin else "company_admin"
    })
    return {"access_token": token}

@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    company = db.query(Company).filter(Company.email == data.email).first()
    if not company or not verify_password(data.password, company.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    print((company))
    token = create_access_token({
        "company_id": company.id,
        "role": "super_admin" if company.is_super_admin else "company_admin"
    })
    return {"access_token": token}

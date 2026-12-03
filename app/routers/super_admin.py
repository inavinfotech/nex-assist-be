import csv
import io
import json
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func, cast, Date, or_
from pydantic import BaseModel
from typing import Optional, List
from app.dependencies.database import get_db
from app.models import Company, UsageLog, Lead, PaymentRecord
from app.dependencies.super_admin import get_super_admin
from app.utils.pagination import paginate_query

router = APIRouter(prefix="/super", tags=["Super Admin"])


@router.get("/companies")
def list_companies(
    response: Response,
    limit: Optional[int] = None,
    offset: int = 0,
    search: Optional[str] = None,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    query = db.query(Company)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(Company.name.ilike(term), Company.email.ilike(term))
        )
    return paginate_query(
        query.order_by(Company.created_at.desc()),
        response,
        limit=limit,
        offset=offset,
    )


@router.get("/companies/{company_id}")
def get_company(
    company_id: str,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")
    return company


@router.post("/companies/{company_id}/credits")
def adjust_credits(
    company_id: str,
    amount: float,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")

    company.credits_balance += amount
    if company.credits_balance < 0:
        company.credits_balance = 0

    db.commit()
    return {
        "company_id": company.id,
        "credits_balance": company.credits_balance
    }


@router.post("/companies/{company_id}/toggle")
def toggle_company(
    company_id: str,
    active: bool,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")

    company.is_active = active
    db.commit()
    return {"status": "updated", "active": company.is_active}


@router.get("/usage/summary")
def usage_summary(
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    return {
        "total_messages": db.query(UsageLog).count(),
        "by_company": db.query(
            UsageLog.company_id
        ).distinct().count()
    }

@router.get("/usage/daily")
def system_daily_usage(
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    date_col = cast(UsageLog.created_at, Date).label("date")
    rows = (
        db.query(date_col, func.count(UsageLog.id).label("messages"))
        .group_by(date_col)
        .order_by(date_col)
        .all()
    )
    return [
        {
            "date": r.date.isoformat() if hasattr(r.date, "isoformat") else r.date,
            "messages": r.messages,
        }
        for r in rows
    ]


class CompanyLimitsUpdate(BaseModel):
    max_chatbots: Optional[int] = None
    max_api_keys_per_chatbot: Optional[int] = None


@router.post("/companies/{company_id}/limits")
def update_company_limits(
    company_id: str,
    limits: CompanyLimitsUpdate,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(404, "Company not found")

    if limits.max_chatbots is not None:
        company.max_chatbots = limits.max_chatbots
    
    if limits.max_api_keys_per_chatbot is not None:
        company.max_api_keys_per_chatbot = limits.max_api_keys_per_chatbot

    db.commit()
    db.refresh(company)
    
    return {
        "status": "updated",
        "max_chatbots": company.max_chatbots,
        "max_api_keys_per_chatbot": company.max_api_keys_per_chatbot
    }


class VolumeDiscountTier(BaseModel):
    threshold: int
    discount: int


class SettingsUpdateRequest(BaseModel):
    price_per_credit: float
    messages_per_credit: int
    credits_per_lead: float = 1.0
    gst_rate: int = 18
    volume_discounts: Optional[List[VolumeDiscountTier]] = None
    credits_per_upload: float = 5.0
    credits_per_url: float = 2.0
    credits_per_faq_convert: float = 1.0
    credits_for_extra_chatbot: float = 50.0
    credits_for_remove_branding: float = 35.0


from app.utils.settings import get_setting, set_setting

@router.get("/settings")
def get_system_settings(
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    price = float(get_setting(db, "price_per_credit", "1.0"))
    messages = int(get_setting(db, "messages_per_credit", "1"))
    credits_per_lead = float(get_setting(db, "credits_per_lead", "1.0"))
    gst_rate = int(get_setting(db, "gst_rate", "18"))
    credits_per_upload = float(get_setting(db, "credits_per_upload", "5.0"))
    credits_per_url = float(get_setting(db, "credits_per_url", "2.0"))
    credits_per_faq_convert = float(get_setting(db, "credits_per_faq_convert", "1.0"))
    credits_for_extra_chatbot = float(get_setting(db, "credits_for_extra_chatbot", "50.0"))
    credits_for_remove_branding = float(get_setting(db, "credits_for_remove_branding", "35.0"))
    
    discounts_json = get_setting(db, "volume_discounts", '[{"threshold": 500, "discount": 10}, {"threshold": 2000, "discount": 20}, {"threshold": 5000, "discount": 25}]')
    try:
        volume_discounts = json.loads(discounts_json)
    except Exception:
        volume_discounts = [
            {"threshold": 500, "discount": 10},
            {"threshold": 2000, "discount": 20},
            {"threshold": 5000, "discount": 25}
        ]
        
    return {
        "price_per_credit": price,
        "messages_per_credit": messages,
        "credits_per_lead": credits_per_lead,
        "gst_rate": gst_rate,
        "volume_discounts": volume_discounts,
        "credits_per_upload": credits_per_upload,
        "credits_per_url": credits_per_url,
        "credits_per_faq_convert": credits_per_faq_convert,
        "credits_for_extra_chatbot": credits_for_extra_chatbot,
        "credits_for_remove_branding": credits_for_remove_branding
    }


@router.post("/settings")
def update_system_settings(
    data: SettingsUpdateRequest,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    if data.price_per_credit <= 0 or data.messages_per_credit <= 0:
        raise HTTPException(status_code=400, detail="Pricing parameters must be positive")
    if data.credits_per_lead < 0:
        raise HTTPException(status_code=400, detail="Credits per lead cannot be negative")
    if data.gst_rate < 0 or data.gst_rate > 100:
        raise HTTPException(status_code=400, detail="GST rate must be between 0 and 100")
    if data.credits_per_upload < 0 or data.credits_per_url < 0 or data.credits_per_faq_convert < 0 or data.credits_for_extra_chatbot < 0 or data.credits_for_remove_branding < 0:
        raise HTTPException(status_code=400, detail="Credit configuration values cannot be negative")
        
    if data.volume_discounts is not None:
        for tier in data.volume_discounts:
            if tier.threshold <= 0:
                raise HTTPException(status_code=400, detail="Volume discount threshold must be positive")
            if tier.discount < 0 or tier.discount > 100:
                raise HTTPException(status_code=400, detail="Volume discount percentage must be between 0 and 100")
    
    set_setting(db, "price_per_credit", str(data.price_per_credit))
    set_setting(db, "messages_per_credit", str(data.messages_per_credit))
    set_setting(db, "credits_per_lead", str(data.credits_per_lead))
    set_setting(db, "gst_rate", str(data.gst_rate))
    set_setting(db, "credits_per_upload", str(data.credits_per_upload))
    set_setting(db, "credits_per_url", str(data.credits_per_url))
    set_setting(db, "credits_per_faq_convert", str(data.credits_per_faq_convert))
    set_setting(db, "credits_for_extra_chatbot", str(data.credits_for_extra_chatbot))
    set_setting(db, "credits_for_remove_branding", str(data.credits_for_remove_branding))
    
    resp_discounts = None
    if data.volume_discounts is not None:
        tiers_dict_list = [{"threshold": t.threshold, "discount": t.discount} for t in data.volume_discounts]
        set_setting(db, "volume_discounts", json.dumps(tiers_dict_list))
        resp_discounts = tiers_dict_list
    else:
        discounts_json = get_setting(db, "volume_discounts", '[{"threshold": 500, "discount": 10}, {"threshold": 2000, "discount": 20}, {"threshold": 5000, "discount": 25}]')
        try:
            resp_discounts = json.loads(discounts_json)
        except Exception:
            resp_discounts = []
    
    return {
        "status": "updated",
        "price_per_credit": data.price_per_credit,
        "messages_per_credit": data.messages_per_credit,
        "credits_per_lead": data.credits_per_lead,
        "gst_rate": data.gst_rate,
        "volume_discounts": resp_discounts,
        "credits_per_upload": data.credits_per_upload,
        "credits_per_url": data.credits_per_url,
        "credits_per_faq_convert": data.credits_per_faq_convert,
        "credits_for_extra_chatbot": data.credits_for_extra_chatbot,
        "credits_for_remove_branding": data.credits_for_remove_branding
    }


@router.get("/leads")
def list_global_leads(
    response: Response,
    company_id: Optional[str] = None,
    limit: Optional[int] = None,
    offset: int = 0,
    search: Optional[str] = None,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    query = db.query(Lead)
    if company_id:
        query = query.filter(Lead.company_id == company_id)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Lead.name.ilike(term),
                Lead.email.ilike(term),
                Lead.phone.ilike(term),
                Lead.company_name.ilike(term),
            )
        )

    leads = paginate_query(
        query.order_by(Lead.created_at.desc()),
        response,
        limit=limit,
        offset=offset,
    )
    
    result = []
    for lead in leads:
        result.append({
            "id": lead.id,
            "chatbot_id": lead.chatbot_id,
            "chatbot_name": lead.chatbot.name if lead.chatbot else "Unknown",
            "company_id": lead.company_id,
            "tenant_company_name": lead.company.name if lead.company else "Unknown",
            "session_id": lead.session_id,
            "name": lead.name,
            "email": lead.email,
            "phone": lead.phone,
            "company_name": lead.company_name,
            "created_at": lead.created_at
        })
    return result


@router.get("/leads/export")
def export_global_leads(
    company_id: Optional[str] = None,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    query = db.query(Lead)
    if company_id:
        query = query.filter(Lead.company_id == company_id)
    
    leads = query.order_by(Lead.created_at.desc()).all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Lead ID", 
        "Name", 
        "Email", 
        "Phone", 
        "Contact Company", 
        "Tenant Company", 
        "Chatbot Name", 
        "Session ID", 
        "Created At"
    ])
    
    for lead in leads:
        writer.writerow([
            lead.id,
            lead.name or "",
            lead.email or "",
            lead.phone or "",
            lead.company_name or "",
            lead.company.name if lead.company else "Unknown",
            lead.chatbot.name if lead.chatbot else "Unknown",
            lead.session_id or "",
            lead.created_at.isoformat() if lead.created_at else "",
        ])
        
    output.seek(0)
    
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=global_leads.csv"
        },
    )


@router.get("/payments")
def list_global_payments(
    response: Response,
    company_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: Optional[int] = None,
    offset: int = 0,
    search: Optional[str] = None,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    query = db.query(PaymentRecord)
    if company_id:
        query = query.filter(PaymentRecord.company_id == company_id)
    if status:
        query = query.filter(PaymentRecord.status == status)
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                PaymentRecord.id.ilike(term),
                PaymentRecord.coupon_code.ilike(term),
                PaymentRecord.razorpay_order_id.ilike(term),
                PaymentRecord.razorpay_payment_id.ilike(term),
            )
        )

    payments = paginate_query(
        query.order_by(PaymentRecord.created_at.desc()),
        response,
        limit=limit,
        offset=offset,
    )
    
    result = []
    for p in payments:
        result.append({
            "id": p.id,
            "company_id": p.company_id,
            "company_name": p.company.name if p.company else "Unknown",
            "company_email": p.company.email if p.company else "Unknown",
            "credits_purchased": p.credits_purchased,
            "purpose": p.purpose,
            "base_amount": p.base_amount,
            "volume_discount": p.volume_discount,
            "coupon_discount": p.coupon_discount,
            "coupon_code": p.coupon_code,
            "gst_rate": p.gst_rate if p.gst_rate is not None else 18,
            "gst_amount": p.gst_amount if p.gst_amount is not None else 0,
            "final_amount": p.final_amount,
            "currency": p.currency,
            "razorpay_order_id": p.razorpay_order_id,
            "razorpay_payment_id": p.razorpay_payment_id,
            "status": p.status,
            "created_at": p.created_at,
            "paid_at": p.paid_at
        })
    return result


@router.get("/payments/summary")
def get_global_payments_summary(
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    total_payments = db.query(PaymentRecord).count()
    paid_payments = db.query(PaymentRecord).filter(PaymentRecord.status == "paid").all()
    
    total_revenue = sum(p.final_amount for p in paid_payments) / 100.0  # Convert to Rupees
    
    # Status counts
    counts = db.query(PaymentRecord.status, func.count(PaymentRecord.id)).group_by(PaymentRecord.status).all()
    status_counts = {status: count for status, count in counts}
        
    return {
        "total_payments": total_payments,
        "total_revenue": total_revenue,
        "status_counts": status_counts
    }


@router.get("/payments/export")
def export_global_payments(
    company_id: Optional[str] = None,
    status: Optional[str] = None,
    _=Depends(get_super_admin),
    db: Session = Depends(get_db)
):
    query = db.query(PaymentRecord)
    if company_id:
        query = query.filter(PaymentRecord.company_id == company_id)
    if status:
        query = query.filter(PaymentRecord.status == status)
        
    payments = query.order_by(PaymentRecord.created_at.desc()).all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Payment ID",
        "Company Name",
        "Company Email",
        "Credits Purchased",
        "Base Amount (INR)",
        "Volume Discount (INR)",
        "Coupon Discount (INR)",
        "GST Rate (%)",
        "GST Amount (INR)",
        "Final Amount Paid (INR)",
        "Razorpay Order ID",
        "Razorpay Payment ID",
        "Coupon Code",
        "Status",
        "Created At",
        "Paid At"
    ])
    
    for p in payments:
        writer.writerow([
            p.id,
            p.company.name if p.company else "Unknown",
            p.company.email if p.company else "Unknown",
            p.credits_purchased,
            p.base_amount / 100.0,
            p.volume_discount / 100.0,
            p.coupon_discount / 100.0,
            p.gst_rate if p.gst_rate is not None else 18,
            (p.gst_amount if p.gst_amount is not None else 0) / 100.0,
            p.final_amount / 100.0,
            p.razorpay_order_id or "",
            p.razorpay_payment_id or "",
            p.coupon_code or "",
            p.status,
            p.created_at.isoformat() if p.created_at else "",
            p.paid_at.isoformat() if p.paid_at else ""
        ])
        
    output.seek(0)
    
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": "attachment; filename=global_payments.csv"
        },
    )


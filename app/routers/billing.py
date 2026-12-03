from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session
from datetime import datetime
from typing import List, Optional
import json

from app.dependencies.database import get_db
from app.dependencies.auth import get_current_company
from app.models import Company, Transaction, PaymentRecord, Coupon, CouponUsage
from app.utils.pagination import paginate_query
from app.schemas.billing import (
    TransactionResponse,
    InitiatePaymentRequest,
    InitiatePaymentResponse,
    VerifyPaymentRequest,
    VerifyPaymentResponse,
    ValidateCouponRequest,
    ValidateCouponResponse,
    PaymentHistoryResponse
)
from app.utils.settings import get_setting
from app.services import payment_service
from app.utils.logger import get_logger

logger = get_logger("nexassist.routers.billing")

router = APIRouter(prefix="/admin/billing", tags=["Billing"])

def calculate_price(credits: int, price_per_credit: float, db: Session) -> tuple[int, int]:
    """
    Calculates the base price and volume discount for credits.
    Returns: (amount_paise, volume_discount_percent)
    """
    discount_pct = 0
    discounts_json = get_setting(db, "volume_discounts", '[{"threshold": 500, "discount": 10}, {"threshold": 2000, "discount": 20}, {"threshold": 5000, "discount": 25}]')
    try:
        tiers = json.loads(discounts_json)
        tiers = sorted(tiers, key=lambda x: x["threshold"], reverse=True)
        for tier in tiers:
            if credits >= tier["threshold"]:
                discount_pct = tier["discount"]
                break
    except Exception:
        # Fallback to static defaults
        if credits >= 5000:
            discount_pct = 25
        elif credits >= 2000:
            discount_pct = 20
        elif credits >= 500:
            discount_pct = 10
            
    rate = price_per_credit * (1 - discount_pct / 100.0)
    amount_paise = int(round(credits * rate * 100))
    return amount_paise, discount_pct

def validate_coupon_internal(db: Session, code: str, amount_paise: int, company_id: str):
    """
    Validates a coupon code internally.
    Returns: (coupon, discount_amount_paise, error_message)
    """
    coupon = db.query(Coupon).filter(Coupon.code == code.upper().strip()).first()
    if not coupon:
        return None, 0, "Coupon not found"
    
    if not coupon.is_active:
        return None, 0, "Coupon is inactive"
    
    now = datetime.utcnow()
    if coupon.valid_until and coupon.valid_until < now:
        return None, 0, "Coupon has expired"
    
    if coupon.max_uses is not None and coupon.current_uses >= coupon.max_uses:
        return None, 0, "Coupon limit reached"
    
    # Check user limit
    user_uses = db.query(CouponUsage).filter(
        CouponUsage.coupon_id == coupon.id,
        CouponUsage.company_id == company_id
    ).count()
    
    if coupon.max_uses_per_user is not None and user_uses >= coupon.max_uses_per_user:
        return None, 0, "You have already used this coupon"
    
    if amount_paise < coupon.min_order_amount:
        return None, 0, f"Minimum order value of ₹{coupon.min_order_amount / 100:.2f} required"
    
    # Calculate discount
    discount_amount = 0
    if coupon.discount_type == "percentage":
        discount_amount = int(round(amount_paise * coupon.discount_value / 100))
        if coupon.max_discount_amount is not None:
            discount_amount = min(discount_amount, coupon.max_discount_amount)
    elif coupon.discount_type == "flat":
        discount_amount = min(coupon.discount_value, amount_paise)
        
    return coupon, discount_amount, None

@router.get("/transactions", response_model=List[TransactionResponse])
def get_transactions(
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    """Retrieve the transaction logs / invoices for the company."""
    txs = db.query(Transaction).filter(
        Transaction.company_id == company_id
    ).order_by(Transaction.created_at.desc()).all()
    return txs

@router.get("/pricing-info")
def get_pricing_info(
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    """Retrieve credit pricing settings for company admin overview."""
    price = float(get_setting(db, "price_per_credit", "1.0"))
    messages = int(get_setting(db, "messages_per_credit", "1"))
    credits_per_lead = float(get_setting(db, "credits_per_lead", "1.0"))
    gst_rate = int(get_setting(db, "gst_rate", "18"))
    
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
        "volume_discounts": volume_discounts
    }

@router.post("/validate-coupon", response_model=ValidateCouponResponse)
def validate_coupon(
    data: ValidateCouponRequest,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    """Validate a coupon and preview the discount for a credit purchase."""
    price_per_credit = float(get_setting(db, "price_per_credit", "1.0"))
    base_amount, _ = calculate_price(data.credits, price_per_credit, db)
    
    coupon, discount_amount, error_msg = validate_coupon_internal(
        db, data.code, base_amount, company_id
    )
    
    if error_msg:
        return ValidateCouponResponse(valid=False, message=error_msg)
        
    subtotal = base_amount - discount_amount
    if subtotal < 0:
        subtotal = 0
        
    gst_rate = int(get_setting(db, "gst_rate", "18"))
    gst_amount = int(round(subtotal * gst_rate / 100.0))
    
    return ValidateCouponResponse(
        valid=True,
        discount_type=coupon.discount_type,
        discount_value=coupon.discount_value,
        discount_amount=discount_amount,
        original_amount=base_amount,
        gst_rate=gst_rate,
        gst_amount=gst_amount,
        final_amount=subtotal + gst_amount
    )

@router.post("/initiate-payment", response_model=InitiatePaymentResponse)
async def initiate_payment(
    data: InitiatePaymentRequest,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    """Initiate a credit purchase and create a pending payment record."""
    if data.credits <= 0:
        raise HTTPException(status_code=400, detail="Credits count must be positive")
        
    price_per_credit = float(get_setting(db, "price_per_credit", "1.0"))
    base_amount_paise, volume_discount_pct = calculate_price(data.credits, price_per_credit, db)
    
    original_price_paise = int(data.credits * price_per_credit * 100)
    volume_discount_amount = original_price_paise - base_amount_paise
    
    coupon_discount_amount = 0
    coupon_code_used = None
    
    if data.coupon_code:
        coupon, discount, error_msg = validate_coupon_internal(
            db, data.coupon_code, base_amount_paise, company_id
        )
        if error_msg:
            raise HTTPException(status_code=400, detail=error_msg)
        coupon_discount_amount = discount
        coupon_code_used = coupon.code

    subtotal_paise = base_amount_paise - coupon_discount_amount
    if subtotal_paise <= 0:
        subtotal_paise = 0
        
    gst_rate = int(get_setting(db, "gst_rate", "18"))
    gst_amount_paise = int(round(subtotal_paise * gst_rate / 100.0))
    final_amount_paise = subtotal_paise + gst_amount_paise

    # Create PaymentRecord
    payment_record = PaymentRecord(
        company_id=company_id,
        credits_purchased=data.credits,
        base_amount=original_price_paise,
        volume_discount=volume_discount_amount,
        coupon_discount=coupon_discount_amount,
        gst_rate=gst_rate,
        gst_amount=gst_amount_paise,
        final_amount=final_amount_paise,
        coupon_code=coupon_code_used,
        status="pending"
    )
    db.add(payment_record)
    db.commit()
    db.refresh(payment_record)

    # Call Payment Portal to create Razorpay order
    try:
        portal_order = await payment_service.create_portal_order(
            amount_paise=final_amount_paise,
            user_id=company_id,
            metadata={
                "payment_record_id": payment_record.id,
                "company_id": company_id,
                "credits": data.credits,
                "coupon_code": coupon_code_used or ""
            }
        )
    except Exception as e:
        # Mark payment record as failed
        payment_record.status = "failed"
        db.commit()
        logger.error(f"Payment Portal order creation failed: {str(e)}", exc_info=True)
        error_msg = str(e)
        if any(term in error_msg.lower() for term in ["connection", "connect", "unreachable", "refused", "timeout"]):
            friendly_detail = "Unable to connect to the payment gateway. Please check your internet connection or try again in a few moments."
        else:
            friendly_detail = f"Order creation failed: {error_msg}"
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=friendly_detail
        )

    # Save Razorpay order id to payment record
    payment_record.razorpay_order_id = portal_order.get("razorpay_order_id")
    db.commit()

    return InitiatePaymentResponse(
        razorpay_order_id=portal_order.get("razorpay_order_id"),
        razorpay_key_id=portal_order.get("key_id"),
        amount=final_amount_paise,
        original_amount=original_price_paise,
        credits=data.credits,
        volume_discount_percent=volume_discount_pct,
        coupon_discount=coupon_discount_amount,
        coupon_code=coupon_code_used,
        gst_rate=gst_rate,
        gst_amount=gst_amount_paise,
        payment_record_id=payment_record.id
    )

@router.post("/verify-payment", response_model=VerifyPaymentResponse)
async def verify_payment(
    data: VerifyPaymentRequest,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    """Verify payment signature and finalize credits / transaction logic."""
    payment_record = db.query(PaymentRecord).filter(
        PaymentRecord.razorpay_order_id == data.razorpay_order_id
    ).first()
    
    if not payment_record:
        raise HTTPException(status_code=404, detail="Payment record not found")
        
    if payment_record.status == "paid":
        company = db.query(Company).filter(Company.id == company_id).first()
        return VerifyPaymentResponse(
            success=True,
            credits_added=payment_record.credits_purchased,
            new_balance=company.credits_balance,
            transaction_id="DUPLICATE"
        )

    # Call Payment Portal to verify signature
    try:
        verification = await payment_service.verify_portal_payment(
            order_id=data.razorpay_order_id,
            payment_id=data.razorpay_payment_id,
            signature=data.razorpay_signature
        )
    except Exception as e:
        payment_record.status = "failed"
        db.commit()
        logger.error(f"Payment verification failed: {str(e)}", exc_info=True)
        error_msg = str(e)
        if any(term in error_msg.lower() for term in ["connection", "connect", "unreachable", "refused", "timeout"]):
            friendly_detail = "Unable to verify payment due to a network connection issue. Please check your internet connection or try again later."
        else:
            friendly_detail = f"Payment verification failed: {error_msg}"
        raise HTTPException(
            status_code=400,
            detail=friendly_detail
        )

    if not verification.get("success"):
        payment_record.status = "failed"
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid signature or verification failed")

    # Update Payment Record
    payment_record.status = "paid"
    payment_record.razorpay_payment_id = data.razorpay_payment_id
    payment_record.paid_at = datetime.utcnow()

    # Apply Coupon usage if exists
    if payment_record.coupon_code:
        coupon = db.query(Coupon).filter(
            Coupon.code == payment_record.coupon_code
        ).first()
        if coupon:
            coupon.current_uses += 1
            usage = CouponUsage(
                coupon_id=coupon.id,
                company_id=company_id,
                payment_record_id=payment_record.id,
                discount_applied=payment_record.coupon_discount
            )
            db.add(usage)

    # Award credits to company
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
        
    company.credits_balance += payment_record.credits_purchased

    # Create Transaction record
    tx = Transaction(
        company_id=company_id,
        amount=int(payment_record.final_amount // 100), # In Rupees
        type="purchase",
        gateway_ref=data.razorpay_payment_id
    )
    db.add(tx)
    
    db.commit()
    db.refresh(company)
    db.refresh(tx)

    return VerifyPaymentResponse(
        success=True,
        credits_added=payment_record.credits_purchased,
        new_balance=company.credits_balance,
        transaction_id=tx.id
    )

@router.get("/payments", response_model=List[PaymentHistoryResponse])
def get_payment_history(
    response: Response,
    limit: Optional[int] = None,
    offset: int = 0,
    company_id: str = Depends(get_current_company),
    db: Session = Depends(get_db)
):
    """Retrieve calling company admin's payment history."""
    records = paginate_query(
        db.query(PaymentRecord)
        .filter(PaymentRecord.company_id == company_id)
        .order_by(PaymentRecord.created_at.desc()),
        response,
        limit=limit,
        offset=offset,
    )
    
    result = []
    for r in records:
        result.append(PaymentHistoryResponse(
            id=r.id,
            company_id=r.company_id,
            company_name=r.company.name if r.company else "Unknown",
            credits_purchased=r.credits_purchased,
            purpose=r.purpose,
            base_amount=r.base_amount,
            volume_discount=r.volume_discount,
            coupon_discount=r.coupon_discount,
            coupon_code=r.coupon_code,
            gst_rate=r.gst_rate if r.gst_rate is not None else 18,
            gst_amount=r.gst_amount if r.gst_amount is not None else 0,
            final_amount=r.final_amount,
            currency=r.currency,
            razorpay_order_id=r.razorpay_order_id,
            razorpay_payment_id=r.razorpay_payment_id,
            status=r.status,
            created_at=r.created_at,
            paid_at=r.paid_at
        ))
    return result

from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class PurchaseCreditsRequest(BaseModel):
    amount: int
    payment_method: str = "mock_stripe"
    mock_success: bool = True

class TransactionResponse(BaseModel):
    id: str
    amount: int
    type: str
    gateway_ref: str
    created_at: datetime

    class Config:
        from_attributes = True

class InitiatePaymentRequest(BaseModel):
    credits: int
    coupon_code: Optional[str] = None

class InitiatePaymentResponse(BaseModel):
    razorpay_order_id: str
    razorpay_key_id: str
    amount: int              # Final amount in paise
    original_amount: int     # Before discounts in paise
    credits: int
    volume_discount_percent: int
    coupon_discount: int     # Coupon discount in paise
    coupon_code: Optional[str] = None
    gst_rate: int            # GST percentage
    gst_amount: int          # GST amount in paise
    payment_record_id: str

class VerifyPaymentRequest(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str

class VerifyPaymentResponse(BaseModel):
    success: bool
    credits_added: int
    new_balance: float
    transaction_id: str

class ValidateCouponRequest(BaseModel):
    code: str
    credits: int

class ValidateCouponResponse(BaseModel):
    valid: bool
    message: Optional[str] = None
    discount_type: Optional[str] = None
    discount_value: Optional[int] = None
    discount_amount: Optional[int] = None
    original_amount: Optional[int] = None
    gst_rate: Optional[int] = None
    gst_amount: Optional[int] = None
    final_amount: Optional[int] = None

class PaymentHistoryResponse(BaseModel):
    id: str
    company_id: str
    company_name: str
    credits_purchased: int
    purpose: str
    base_amount: int
    volume_discount: int
    coupon_discount: int
    coupon_code: Optional[str]
    gst_rate: int
    gst_amount: int
    final_amount: int
    currency: str
    razorpay_order_id: Optional[str]
    razorpay_payment_id: Optional[str]
    status: str
    created_at: datetime
    paid_at: Optional[datetime]

    class Config:
        from_attributes = True

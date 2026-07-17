from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class CouponCreate(BaseModel):
    code: str
    description: Optional[str] = None
    discount_type: str          # "percentage" | "flat"
    discount_value: int         # Percentage (e.g. 20) or Flat in Paise (e.g. 20000)
    max_discount_amount: Optional[int] = None # In Paise
    min_order_amount: int = 0   # In Paise
    max_uses: Optional[int] = None
    max_uses_per_user: int = 1
    valid_until: Optional[datetime] = None

class CouponUpdate(BaseModel):
    description: Optional[str] = None
    discount_type: Optional[str] = None
    discount_value: Optional[int] = None
    max_discount_amount: Optional[int] = None
    min_order_amount: Optional[int] = None
    max_uses: Optional[int] = None
    max_uses_per_user: Optional[int] = None
    is_active: Optional[bool] = None
    valid_until: Optional[datetime] = None

class CouponResponse(BaseModel):
    id: str
    code: str
    description: Optional[str]
    discount_type: str
    discount_value: int
    max_discount_amount: Optional[int]
    min_order_amount: int
    max_uses: Optional[int]
    max_uses_per_user: int
    current_uses: int
    is_active: bool
    valid_from: datetime
    valid_until: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True

class CouponUsageResponse(BaseModel):
    id: str
    coupon_id: str
    company_id: str
    company_name: str
    payment_record_id: Optional[str]
    discount_applied: int
    used_at: datetime

    class Config:
        from_attributes = True

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime

from app.dependencies.database import get_db
from app.dependencies.super_admin import get_super_admin
from app.models import Coupon, CouponUsage, Company
from app.schemas.coupon import CouponCreate, CouponUpdate, CouponResponse, CouponUsageResponse

router = APIRouter(prefix="/super/coupons", tags=["Super Admin Coupons"])

@router.get("", response_model=List[CouponResponse])
def list_coupons(
    db: Session = Depends(get_db),
    _=Depends(get_super_admin)
):
    """List all coupons (Super Admin only)."""
    return db.query(Coupon).order_by(Coupon.created_at.desc()).all()

@router.post("", response_model=CouponResponse, status_code=status.HTTP_201_CREATED)
def create_coupon(
    data: CouponCreate,
    db: Session = Depends(get_db),
    _=Depends(get_super_admin)
):
    """Create a new coupon (Super Admin only)."""
    # Check if code already exists
    existing = db.query(Coupon).filter(Coupon.code == data.code.upper().strip()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Coupon code '{data.code}' already exists."
        )

    new_coupon = Coupon(
        code=data.code.upper().strip(),
        description=data.description,
        discount_type=data.discount_type,
        discount_value=data.discount_value,
        max_discount_amount=data.max_discount_amount,
        min_order_amount=data.min_order_amount,
        max_uses=data.max_uses,
        max_uses_per_user=data.max_uses_per_user,
        valid_until=data.valid_until,
        is_active=True
    )
    db.add(new_coupon)
    db.commit()
    db.refresh(new_coupon)
    return new_coupon

@router.put("/{coupon_id}", response_model=CouponResponse)
def update_coupon(
    coupon_id: str,
    data: CouponUpdate,
    db: Session = Depends(get_db),
    _=Depends(get_super_admin)
):
    """Update coupon fields (Super Admin only)."""
    coupon = db.query(Coupon).filter(Coupon.id == coupon_id).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(coupon, field, value)

    db.commit()
    db.refresh(coupon)
    return coupon

@router.delete("/{coupon_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_coupon(
    coupon_id: str,
    db: Session = Depends(get_db),
    _=Depends(get_super_admin)
):
    """Delete a coupon (Super Admin only)."""
    coupon = db.query(Coupon).filter(Coupon.id == coupon_id).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")
    
    db.delete(coupon)
    db.commit()
    return None

@router.get("/{coupon_id}/usages", response_model=List[CouponUsageResponse])
def get_coupon_usages(
    coupon_id: str,
    db: Session = Depends(get_db),
    _=Depends(get_super_admin)
):
    """Get redemption history for a coupon (Super Admin only)."""
    coupon = db.query(Coupon).filter(Coupon.id == coupon_id).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found")

    usages = db.query(CouponUsage).filter(CouponUsage.coupon_id == coupon_id).order_by(CouponUsage.used_at.desc()).all()
    
    # Map to schema with company name
    result = []
    for usage in usages:
        result.append(CouponUsageResponse(
            id=usage.id,
            coupon_id=usage.coupon_id,
            company_id=usage.company_id,
            company_name=usage.company.name if usage.company else "Unknown",
            payment_record_id=usage.payment_record_id,
            discount_applied=usage.discount_applied,
            used_at=usage.used_at
        ))
    return result

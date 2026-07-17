import httpx
from app.config import settings

def get_headers():
    return {
        "x-app-key": settings.PAYMENT_PORTAL_APP_KEY,
        "x-app-secret": settings.PAYMENT_PORTAL_APP_SECRET,
    }

async def create_portal_order(amount_paise: int, user_id: str, metadata: dict = None):
    """
    Calls POST /payments/create-order on the Payment Portal.
    Returns the order details including razorpay_order_id, amount, and key_id.
    """
    url = f"{settings.PAYMENT_PORTAL_URL}/payments/create-order"
    payload = {
        "user_id": user_id,
        "amount": amount_paise,
        "currency": "INR",
        "metadata_info": metadata or {}
    }
    
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(url, headers=get_headers(), json=payload)
        response.raise_for_status()
        return response.json()

async def verify_portal_payment(order_id: str, payment_id: str, signature: str):
    """
    Calls POST /payments/verify-payment on the Payment Portal to check
    signature validity and complete payment status.
    """
    url = f"{settings.PAYMENT_PORTAL_URL}/payments/verify-payment"
    payload = {
        "razorpay_order_id": order_id,
        "razorpay_payment_id": payment_id,
        "razorpay_signature": signature
    }
    
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(url, headers=get_headers(), json=payload)
        response.raise_for_status()
        return response.json()

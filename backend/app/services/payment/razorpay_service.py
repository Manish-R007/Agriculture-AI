"""
AgriConnect AI - Razorpay Test Mode Service
Creates Razorpay orders and verifies HMAC-SHA256 payment signatures.
"""

import razorpay
from fastapi import HTTPException, status
from app.core.config import settings


def _get_razorpay_client() -> razorpay.Client:
    key_id = settings.RAZORPAY_KEY_ID.strip()
    key_secret = settings.RAZORPAY_KEY_SECRET.strip()
    if (
        not key_id
        or not key_secret
        or "your_key_id" in key_id
        or "your_razorpay" in key_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Razorpay Test Mode keys are not configured. Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET in backend/.env.",
        )
    return razorpay.Client(auth=(key_id, key_secret))


def create_razorpay_order(amount_inr: float, receipt: str, notes: dict = None) -> dict:
    """Create an order in Razorpay Test Mode (amount converted to paise)."""
    client = _get_razorpay_client()
    amount_paise = int(round(amount_inr * 100))
    if amount_paise < 100:
        raise HTTPException(
            status_code=400,
            detail="Minimum Razorpay order amount is ₹1.00 (100 paise).",
        )
    try:
        order = client.order.create(
            {
                "amount": amount_paise,
                "currency": "INR",
                "receipt": receipt[:40],
                "notes": notes or {},
            }
        )
        return order
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to create Razorpay order: {str(exc)}",
        )


def verify_razorpay_signature(
    razorpay_order_id: str,
    razorpay_payment_id: str,
    razorpay_signature: str,
) -> bool:
    """Verify Razorpay payment signature using HMAC-SHA256."""
    client = _get_razorpay_client()
    try:
        client.utility.verify_payment_signature(
            {
                "razorpay_order_id": razorpay_order_id,
                "razorpay_payment_id": razorpay_payment_id,
                "razorpay_signature": razorpay_signature,
            }
        )
        return True
    except Exception:
        return False

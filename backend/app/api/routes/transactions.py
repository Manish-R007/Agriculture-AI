"""
AgriConnect AI - Transaction History Routes
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException
from beanie import PydanticObjectId

from app.core.security import get_current_user
from app.models.user import User
from app.models.transaction import Transaction
from app.schemas.payment import TransactionResponse

router = APIRouter()


def serialize_transaction(tx: Transaction) -> TransactionResponse:
    return TransactionResponse(
        id=str(tx.id),
        product_id=tx.product_id,
        bid_id=tx.bid_id,
        farmer_id=tx.farmer_id,
        buyer_id=tx.buyer_id,
        crop_name=tx.crop_name,
        quantity=tx.quantity,
        unit=tx.unit,
        amount=tx.amount,
        status=tx.status,
        razorpay_order_id=tx.razorpay_order_id,
        razorpay_payment_id=tx.razorpay_payment_id,
        payment_method=tx.payment_method,
        reward_points_earned=tx.reward_points_earned,
        created_at=tx.created_at,
        completed_at=tx.completed_at,
    )


@router.get("/", response_model=List[TransactionResponse])
async def list_my_transactions(current_user: User = Depends(get_current_user)):
    """List transactions belonging to the current user (or all for admin)."""
    uid = str(current_user.id)
    if current_user.role == "admin":
        txs = await Transaction.find_all().sort("-created_at").to_list()
    elif current_user.role == "farmer":
        txs = await Transaction.find(Transaction.farmer_id == uid).sort("-created_at").to_list()
    else:
        txs = await Transaction.find(Transaction.buyer_id == uid).sort("-created_at").to_list()
    return [serialize_transaction(t) for t in txs]


@router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: str,
    current_user: User = Depends(get_current_user),
):
    """Get a single transaction receipt (authorized parties or admin only)."""
    try:
        tx = await Transaction.get(PydanticObjectId(transaction_id))
    except Exception:
        tx = None

    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found.")

    uid = str(current_user.id)
    if current_user.role != "admin" and tx.farmer_id != uid and tx.buyer_id != uid:
        raise HTTPException(status_code=403, detail="Unauthorized.")

    return serialize_transaction(tx)

"""
AgriConnect AI - Razorpay Test Mode Payment Routes
Handles creating Razorpay orders and verifying HMAC-SHA256 signatures for
bid transactions and buyer wallet top-ups.
"""

from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from beanie import PydanticObjectId
from pymongo import ReturnDocument

from app.core.config import settings
from app.core.security import get_current_buyer
from app.core.websocket_manager import manager
from app.models.user import User
from app.models.transaction import Transaction
from app.models.wallet import Wallet, WalletTransaction
from app.schemas.payment import (
    RazorpayOrderCreateRequest,
    RazorpayOrderResponse,
    RazorpayVerifyRequest,
)
from app.services.payment.razorpay_service import (
    create_razorpay_order,
    verify_razorpay_signature,
)
from app.services.reward_service import award_points_for_transaction
from app.services.notification_service import create_and_send_notification

router = APIRouter()


async def _get_or_create_wallet(user_id: str) -> Wallet:
    wallet = await Wallet.find_one(Wallet.user_id == user_id)
    if not wallet:
        wallet = Wallet(user_id=user_id, balance=0.0, currency="INR", is_active=True)
        await wallet.insert()
    return wallet


async def _finalize_transaction_completion(
    tx: Transaction,
    payment_method: str,
    razorpay_payment_id: str = None,
    razorpay_signature: str = None,
) -> int:
    """Award farmer reward points and notify both parties after completion."""
    points = await award_points_for_transaction(tx)

    await create_and_send_notification(
        user_id=tx.farmer_id,
        title=f"Payment Received: {tx.crop_name}",
        message=f"Payment of ₹{tx.amount:,.2f} completed via {payment_method}. You earned {points} reward points!",
        notif_type="payment_received",
        reference_id=str(tx.id),
        reference_type="transaction",
    )
    await create_and_send_notification(
        user_id=tx.buyer_id,
        title=f"Purchase Completed: {tx.crop_name}",
        message=f"Your payment of ₹{tx.amount:,.2f} for {tx.crop_name} was confirmed.",
        notif_type="transaction_completed",
        reference_id=str(tx.id),
        reference_type="transaction",
    )

    payload = {
        "type": "transaction_completed",
        "transaction_id": str(tx.id),
        "product_id": tx.product_id,
        "amount": tx.amount,
        "status": "completed",
        "reward_points_earned": points,
    }
    await manager.send_to_user(tx.farmer_id, payload)
    await manager.send_to_user(tx.buyer_id, payload)
    return points


@router.post("/create-order", response_model=RazorpayOrderResponse)
async def create_order(
    payload: RazorpayOrderCreateRequest,
    current_buyer: User = Depends(get_current_buyer),
):
    """Create a Razorpay Test Mode order for a transaction or wallet top-up."""
    if payload.purpose == "transaction":
        if not payload.transaction_id:
            raise HTTPException(status_code=400, detail="transaction_id is required.")
        try:
            tx = await Transaction.get(PydanticObjectId(payload.transaction_id))
        except Exception:
            tx = None
        if not tx:
            raise HTTPException(status_code=404, detail="Transaction not found.")
        if tx.buyer_id != str(current_buyer.id):
            raise HTTPException(status_code=403, detail="Not authorized for this transaction.")
        if tx.status == "completed":
            raise HTTPException(status_code=400, detail="Transaction is already completed.")

        order = create_razorpay_order(
            amount_inr=tx.amount,
            receipt=f"tx_{str(tx.id)}",
            notes={"purpose": "transaction", "transaction_id": str(tx.id), "buyer_id": str(current_buyer.id)},
        )
        tx.razorpay_order_id = order["id"]
        tx.status = "payment_initiated"
        await tx.save()

        return RazorpayOrderResponse(
            order_id=order["id"],
            amount_paise=order["amount"],
            amount_inr=tx.amount,
            currency=order.get("currency", "INR"),
            key_id=settings.RAZORPAY_KEY_ID,
            purpose="transaction",
            transaction_id=str(tx.id),
        )

    # Wallet top-up
    if not payload.amount_inr or payload.amount_inr <= 0:
        raise HTTPException(status_code=400, detail="amount_inr must be greater than 0 for wallet top-up.")

    wallet = await _get_or_create_wallet(str(current_buyer.id))
    order = create_razorpay_order(
        amount_inr=payload.amount_inr,
        receipt=f"wal_{str(current_buyer.id)[:12]}",
        notes={"purpose": "wallet_topup", "buyer_id": str(current_buyer.id)},
    )

    pending_wtx = WalletTransaction(
        wallet_id=str(wallet.id),
        user_id=str(current_buyer.id),
        type="credit",
        amount=payload.amount_inr,
        description=f"Wallet top-up via Razorpay (Order {order['id']})",
        reference_id=order["id"],
        balance_after=wallet.balance,
        status="pending",
    )
    await pending_wtx.insert()

    return RazorpayOrderResponse(
        order_id=order["id"],
        amount_paise=order["amount"],
        amount_inr=payload.amount_inr,
        currency=order.get("currency", "INR"),
        key_id=settings.RAZORPAY_KEY_ID,
        purpose="wallet_topup",
    )


@router.post("/verify")
async def verify_payment(
    payload: RazorpayVerifyRequest,
    current_buyer: User = Depends(get_current_buyer),
):
    """Verify Razorpay Test Mode HMAC-SHA256 payment signature and finalize state."""
    is_valid = verify_razorpay_signature(
        payload.razorpay_order_id,
        payload.razorpay_payment_id,
        payload.razorpay_signature,
    )
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Razorpay payment signature.",
        )

    now = datetime.now(timezone.utc)

    if payload.purpose == "transaction":
        if not payload.transaction_id:
            raise HTTPException(status_code=400, detail="transaction_id is required.")
        try:
            tx_oid = PydanticObjectId(payload.transaction_id)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid transaction_id.")

        # Atomic check-and-update prevents duplicate completion
        motor_tx = Transaction.get_motor_collection()
        updated_doc = await motor_tx.find_one_and_update(
            {
                "_id": tx_oid,
                "buyer_id": str(current_buyer.id),
                "razorpay_order_id": payload.razorpay_order_id,
                "status": {"$in": ["pending", "payment_initiated"]},
            },
            {
                "$set": {
                    "status": "completed",
                    "razorpay_payment_id": payload.razorpay_payment_id,
                    "razorpay_signature": payload.razorpay_signature,
                    "payment_method": "razorpay_test",
                    "completed_at": now,
                }
            },
            return_document=ReturnDocument.AFTER,
        )
        if not updated_doc:
            raise HTTPException(
                status_code=409,
                detail="Transaction already completed, mismatched order, or unauthorized.",
            )

        tx = await Transaction.get(tx_oid)
        points = await _finalize_transaction_completion(
            tx, "Razorpay Test Mode", payload.razorpay_payment_id, payload.razorpay_signature
        )
        return {
            "success": True,
            "message": "Payment verified and transaction completed.",
            "transaction_id": str(tx.id),
            "status": "completed",
            "reward_points_earned": points,
        }

    # Wallet top-up verification (atomic pending -> completed prevents replay)
    motor_wtx = WalletTransaction.get_motor_collection()
    wtx_doc = await motor_wtx.find_one_and_update(
        {
            "user_id": str(current_buyer.id),
            "reference_id": payload.razorpay_order_id,
            "status": "pending",
            "type": "credit",
        },
        {"$set": {"status": "completed"}},
        return_document=ReturnDocument.AFTER,
    )
    if not wtx_doc:
        raise HTTPException(
            status_code=409,
            detail="Wallet top-up order not found or already credited.",
        )

    wallet = await _get_or_create_wallet(str(current_buyer.id))
    motor_wallet = Wallet.get_motor_collection()
    updated_wallet = await motor_wallet.find_one_and_update(
        {"_id": wallet.id},
        {"$inc": {"balance": wtx_doc["amount"]}, "$set": {"updated_at": now}},
        return_document=ReturnDocument.AFTER,
    )
    new_balance = round(updated_wallet["balance"], 2)

    await motor_wtx.update_one(
        {"_id": wtx_doc["_id"]},
        {
            "$set": {
                "balance_after": new_balance,
                "reference_id": payload.razorpay_payment_id,
                "description": f"Wallet credited via Razorpay ({payload.razorpay_payment_id})",
            }
        },
    )

    await create_and_send_notification(
        user_id=str(current_buyer.id),
        title="Wallet Credited",
        message=f"₹{wtx_doc['amount']:,.2f} added to your prepaid wallet. New balance: ₹{new_balance:,.2f}.",
        notif_type="wallet_credited",
        reference_id=str(wallet.id),
        reference_type="wallet",
    )
    await manager.send_to_user(
        str(current_buyer.id),
        {"type": "wallet_updated", "balance": new_balance},
    )

    return {
        "success": True,
        "message": "Wallet top-up verified and credited.",
        "balance": new_balance,
    }

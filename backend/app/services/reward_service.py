"""
AgriConnect AI - Farmer Reward Points Service
Rule-based reward calculation, tier progression, and atomic redemption.
"""

from datetime import datetime, timezone
import uuid
from fastapi import HTTPException
from pymongo import ReturnDocument

from app.models.reward import RewardPoints, RewardHistory
from app.models.reward_rule import RewardRule
from app.models.transaction import Transaction
from app.services.notification_service import create_and_send_notification


async def get_or_create_reward_rules() -> RewardRule:
    """Fetch active reward rules from MongoDB, creating default config if absent."""
    rule = await RewardRule.find_one(RewardRule.rule_key == "default")
    if not rule:
        rule = RewardRule(rule_key="default")
        await rule.insert()
    return rule


def compute_level(points: int, rule: RewardRule) -> str:
    if points >= rule.platinum_threshold:
        return "Platinum"
    if points >= rule.gold_threshold:
        return "Gold"
    if points >= rule.silver_threshold:
        return "Silver"
    return "Bronze"


async def get_or_create_farmer_rewards(farmer_id: str) -> RewardPoints:
    doc = await RewardPoints.find_one(RewardPoints.user_id == farmer_id)
    if not doc:
        doc = RewardPoints(
            user_id=farmer_id,
            total_points=0,
            current_level="Bronze",
            transactions_count=0,
        )
        await doc.insert()
    return doc


async def award_points_for_transaction(tx: Transaction) -> int:
    """Award reward points to farmer for a completed transaction (idempotent)."""
    existing = await RewardHistory.find_one(
        RewardHistory.transaction_id == str(tx.id),
        RewardHistory.type == "earned",
    )
    if existing:
        return existing.points

    rule = await get_or_create_reward_rules()
    points = max(1, int((tx.amount / 100.0) * rule.points_per_100_inr))

    reward_doc = await get_or_create_farmer_rewards(tx.farmer_id)
    now = datetime.now(timezone.utc)

    motor_col = RewardPoints.get_motor_collection()
    updated = await motor_col.find_one_and_update(
        {"_id": reward_doc.id},
        {
            "$inc": {"total_points": points, "transactions_count": 1},
            "$set": {"updated_at": now},
        },
        return_document=ReturnDocument.AFTER,
    )
    new_total = updated["total_points"]
    new_level = compute_level(new_total, rule)
    if updated.get("current_level") != new_level:
        await motor_col.update_one(
            {"_id": reward_doc.id}, {"$set": {"current_level": new_level}}
        )

    history = RewardHistory(
        user_id=tx.farmer_id,
        transaction_id=str(tx.id),
        points=points,
        type="earned",
        description=f"Earned {points} pts for selling {tx.quantity} {tx.unit} of {tx.crop_name} (₹{tx.amount:,.2f})",
        created_at=now,
    )
    await history.insert()

    tx.reward_points_earned = points
    await tx.save()

    await create_and_send_notification(
        user_id=tx.farmer_id,
        title=f"Earned {points} Reward Points!",
        message=f"You earned {points} loyalty points for completing the sale of {tx.crop_name}. Total: {new_total} pts ({new_level}).",
        notif_type="reward_earned",
        reference_id=str(tx.id),
        reference_type="transaction",
    )
    return points


async def redeem_farmer_points(farmer_id: str, points_to_redeem: int, item_label: str) -> dict:
    """Atomically redeem farmer reward points for an equipment discount voucher."""
    if points_to_redeem <= 0:
        raise HTTPException(status_code=400, detail="Points to redeem must be positive.")

    rule = await get_or_create_reward_rules()
    reward_doc = await get_or_create_farmer_rewards(farmer_id)
    now = datetime.now(timezone.utc)

    motor_col = RewardPoints.get_motor_collection()
    updated = await motor_col.find_one_and_update(
        {"_id": reward_doc.id, "total_points": {"$gte": points_to_redeem}},
        {"$inc": {"total_points": -points_to_redeem}, "$set": {"updated_at": now}},
        return_document=ReturnDocument.AFTER,
    )
    if not updated:
        raise HTTPException(status_code=400, detail="Insufficient reward points balance.")

    new_total = updated["total_points"]
    new_level = compute_level(new_total, rule)
    await motor_col.update_one(
        {"_id": reward_doc.id}, {"$set": {"current_level": new_level}}
    )

    discount_inr = round((points_to_redeem / 100.0) * rule.discount_per_100_points_inr, 2)
    voucher_code = f"AGRI-{uuid.uuid4().hex[:8].upper()}"

    history = RewardHistory(
        user_id=farmer_id,
        points=-points_to_redeem,
        type="redeemed",
        description=f"Redeemed {points_to_redeem} pts for ₹{discount_inr:,.2f} discount on {item_label} (Code: {voucher_code})",
        created_at=now,
    )
    await history.insert()

    return {
        "voucher_code": voucher_code,
        "discount_inr": discount_inr,
        "points_redeemed": points_to_redeem,
        "remaining_points": new_total,
        "current_level": new_level,
    }

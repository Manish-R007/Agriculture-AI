"""
AgriConnect AI - Farmer Reward Points Routes
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.security import get_current_user, get_current_farmer
from app.models.user import User
from app.models.reward import RewardHistory
from app.services.reward_service import (
    get_or_create_farmer_rewards,
    get_or_create_reward_rules,
    redeem_farmer_points,
)

router = APIRouter()


class RedeemPointsRequest(BaseModel):
    points: int = Field(..., gt=0)
    item_label: str = Field(..., min_length=2, max_length=200)


@router.get("/me")
async def get_my_rewards(current_farmer: User = Depends(get_current_farmer)):
    """Get farmer's reward points balance, level, progress, and reward history."""
    uid = str(current_farmer.id)
    doc = await get_or_create_farmer_rewards(uid)
    rule = await get_or_create_reward_rules()

    thresholds = {
        "Bronze": ("Silver", rule.silver_threshold),
        "Silver": ("Gold", rule.gold_threshold),
        "Gold": ("Platinum", rule.platinum_threshold),
        "Platinum": ("Platinum", rule.platinum_threshold),
    }
    next_level, target = thresholds.get(doc.current_level, ("Silver", rule.silver_threshold))
    prev_floor = {
        "Bronze": 0,
        "Silver": rule.silver_threshold,
        "Gold": rule.gold_threshold,
        "Platinum": rule.platinum_threshold,
    }.get(doc.current_level, 0)

    if doc.current_level == "Platinum":
        points_to_next = 0
        progress_pct = 100.0
    else:
        points_to_next = max(0, target - doc.total_points)
        span = max(1, target - prev_floor)
        progress_pct = round(min(100.0, ((doc.total_points - prev_floor) / span) * 100.0), 1)

    history = (
        await RewardHistory.find(RewardHistory.user_id == uid)
        .sort("-created_at")
        .to_list()
    )

    return {
        "user_id": uid,
        "total_points": doc.total_points,
        "current_level": doc.current_level,
        "next_level": next_level,
        "points_to_next_level": points_to_next,
        "progress_percent": progress_pct,
        "transactions_count": doc.transactions_count,
        "rules": {
            "points_per_100_inr": rule.points_per_100_inr,
            "discount_per_100_points_inr": rule.discount_per_100_points_inr,
            "silver_threshold": rule.silver_threshold,
            "gold_threshold": rule.gold_threshold,
            "platinum_threshold": rule.platinum_threshold,
        },
        "history": [
            {
                "id": str(h.id),
                "transaction_id": h.transaction_id,
                "points": h.points,
                "type": h.type,
                "description": h.description,
                "created_at": h.created_at,
            }
            for h in history
        ],
    }


@router.get("/rules")
async def get_reward_rules(current_user: User = Depends(get_current_user)):
    """Get active platform reward rules."""
    rule = await get_or_create_reward_rules()
    return {
        "points_per_100_inr": rule.points_per_100_inr,
        "first_listing_bonus": rule.first_listing_bonus,
        "profile_completion_bonus": rule.profile_completion_bonus,
        "silver_threshold": rule.silver_threshold,
        "gold_threshold": rule.gold_threshold,
        "platinum_threshold": rule.platinum_threshold,
        "discount_per_100_points_inr": rule.discount_per_100_points_inr,
        "updated_at": rule.updated_at,
    }


@router.post("/redeem")
async def redeem_points(
    payload: RedeemPointsRequest,
    current_farmer: User = Depends(get_current_farmer),
):
    """Redeem reward points for an agricultural equipment discount voucher."""
    result = await redeem_farmer_points(
        str(current_farmer.id), payload.points, payload.item_label
    )
    return {"success": True, **result}

"""
AgriConnect AI - Administrator & Moderation Routes
Protected by role-based access control (get_current_admin) for admin actions,
plus user report submission endpoint.
"""

from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from beanie import PydanticObjectId

from app.core.security import get_current_user, get_current_admin
from app.core.websocket_manager import manager
from app.models.user import User
from app.models.product import Product
from app.models.bid import Bid
from app.models.transaction import Transaction
from app.models.reward import RewardPoints
from app.models.reward_rule import RewardRule
from app.models.equipment import Equipment
from app.models.report import Report
from app.services.auth_service import serialize_user
from app.services.reward_service import get_or_create_reward_rules

router = APIRouter()


class RewardRuleUpdateRequest(BaseModel):
    points_per_100_inr: int = Field(..., ge=0, le=1000)
    first_listing_bonus: int = Field(..., ge=0, le=5000)
    profile_completion_bonus: int = Field(..., ge=0, le=5000)
    silver_threshold: int = Field(..., ge=1)
    gold_threshold: int = Field(..., ge=1)
    platinum_threshold: int = Field(..., ge=1)
    discount_per_100_points_inr: float = Field(..., ge=0)


class ReportCreateRequest(BaseModel):
    target_type: str = Field(..., pattern="^(listing|user|equipment)$")
    target_id: str
    reason: str = Field(..., min_length=5, max_length=1000)


class ReportResolveRequest(BaseModel):
    status: str = Field(..., pattern="^(open|resolved|dismissed)$")
    admin_notes: Optional[str] = Field(None, max_length=1000)


@router.post("/reports")
async def submit_moderation_report(
    payload: ReportCreateRequest,
    current_user: User = Depends(get_current_user),
):
    """Allow any authenticated user to report a suspicious listing or account."""
    rep = Report(
        reporter_id=str(current_user.id),
        reporter_name=current_user.full_name,
        target_type=payload.target_type,
        target_id=payload.target_id,
        reason=payload.reason.strip(),
        status="open",
    )
    await rep.insert()
    return {"success": True, "report_id": str(rep.id)}


@router.get("/stats")
async def get_platform_stats(admin: User = Depends(get_current_admin)):
    """Real-time platform statistics queried from MongoDB (Admin only)."""
    total_farmers = await User.find(User.role == "farmer").count()
    total_buyers = await User.find(User.role == "buyer").count()
    total_listings = await Product.count()
    active_listings = await Product.find({"status": {"$in": ["active", "bidding"]}}).count()
    total_bids = await Bid.count()
    total_transactions = await Transaction.count()
    completed_txs = await Transaction.find(Transaction.status == "completed").to_list()
    total_volume = sum(t.amount for t in completed_txs)
    total_equipment = await Equipment.count()
    open_reports = await Report.find(Report.status == "open").count()
    reward_docs = await RewardPoints.find_all().to_list()
    total_reward_points = sum(r.total_points for r in reward_docs)

    return {
        "total_farmers": total_farmers,
        "total_buyers": total_buyers,
        "total_listings": total_listings,
        "active_listings": active_listings,
        "total_bids": total_bids,
        "total_transactions": total_transactions,
        "completed_transactions": len(completed_txs),
        "total_trade_volume_inr": round(total_volume, 2),
        "total_equipment": total_equipment,
        "open_reports": open_reports,
        "total_reward_points_issued": total_reward_points,
        "online_users_count": manager.get_online_users_count(),
    }


@router.get("/users")
async def admin_list_users(admin: User = Depends(get_current_admin)):
    users = await User.find_all().sort("-created_at").to_list()
    return [serialize_user(u) for u in users]


@router.put("/users/{user_id}/toggle-active")
async def admin_toggle_user_active(
    user_id: str,
    admin: User = Depends(get_current_admin),
):
    if user_id == str(admin.id):
        raise HTTPException(status_code=400, detail="Cannot deactivate your own admin account.")
    try:
        user = await User.get(PydanticObjectId(user_id))
    except Exception:
        user = None
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    user.is_active = not user.is_active
    user.updated_at = datetime.now(timezone.utc)
    await user.save()
    return {"success": True, "user_id": user_id, "is_active": user.is_active}


@router.get("/listings")
async def admin_list_products(admin: User = Depends(get_current_admin)):
    from app.api.routes.products import serialize_product
    items = await Product.find_all().sort("-created_at").limit(100).to_list()
    return [serialize_product(p) for p in items]


@router.get("/bids")
async def admin_list_bids(admin: User = Depends(get_current_admin)):
    from app.api.routes.bids import serialize_bid
    items = await Bid.find_all().sort("-created_at").limit(100).to_list()
    return [serialize_bid(b) for b in items]


@router.get("/transactions")
async def admin_list_transactions(admin: User = Depends(get_current_admin)):
    from app.api.routes.transactions import serialize_transaction
    items = await Transaction.find_all().sort("-created_at").limit(100).to_list()
    return [serialize_transaction(t) for t in items]


@router.get("/rewards")
async def admin_list_rewards(admin: User = Depends(get_current_admin)):
    docs = await RewardPoints.find_all().sort("-total_points").to_list()
    return [
        {
            "user_id": d.user_id,
            "total_points": d.total_points,
            "current_level": d.current_level,
            "transactions_count": d.transactions_count,
            "updated_at": d.updated_at,
        }
        for d in docs
    ]


@router.put("/reward-rules")
async def admin_update_reward_rules(
    payload: RewardRuleUpdateRequest,
    admin: User = Depends(get_current_admin),
):
    rule = await get_or_create_reward_rules()
    for k, v in payload.model_dump().items():
        setattr(rule, k, v)
    rule.updated_at = datetime.now(timezone.utc)
    await rule.save()
    return {"success": True, "rules": payload.model_dump()}


@router.get("/reports")
async def admin_list_reports(admin: User = Depends(get_current_admin)):
    reports = await Report.find_all().sort("-created_at").to_list()
    return [
        {
            "id": str(r.id),
            "reporter_id": r.reporter_id,
            "reporter_name": r.reporter_name,
            "target_type": r.target_type,
            "target_id": r.target_id,
            "reason": r.reason,
            "status": r.status,
            "admin_notes": r.admin_notes,
            "created_at": r.created_at,
            "resolved_at": r.resolved_at,
        }
        for r in reports
    ]


@router.put("/reports/{report_id}")
async def admin_resolve_report(
    report_id: str,
    payload: ReportResolveRequest,
    admin: User = Depends(get_current_admin),
):
    try:
        rep = await Report.get(PydanticObjectId(report_id))
    except Exception:
        rep = None
    if not rep:
        raise HTTPException(status_code=404, detail="Report not found.")
    rep.status = payload.status
    rep.admin_notes = payload.admin_notes
    rep.resolved_at = datetime.now(timezone.utc) if payload.status != "open" else None
    await rep.save()
    return {"success": True, "status": rep.status}

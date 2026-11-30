"""
AgriConnect AI - Real-Time Notifications Routes
"""

from fastapi import APIRouter, Depends, HTTPException
from beanie import PydanticObjectId

from app.core.security import get_current_user
from app.models.notification import Notification
from app.models.user import User

router = APIRouter()


@router.get("/")
async def get_my_notifications(current_user: User = Depends(get_current_user)):
    """Get notifications for the authenticated user plus unread count."""
    uid = str(current_user.id)
    items = (
        await Notification.find(Notification.user_id == uid)
        .sort("-created_at")
        .limit(50)
        .to_list()
    )
    unread_count = sum(1 for n in items if not n.is_read)
    return {
        "unread_count": unread_count,
        "notifications": [
            {
                "id": str(n.id),
                "user_id": n.user_id,
                "title": n.title,
                "message": n.message,
                "type": n.type,
                "reference_id": n.reference_id,
                "reference_type": n.reference_type,
                "is_read": n.is_read,
                "created_at": n.created_at,
            }
            for n in items
        ],
    }


@router.put("/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    current_user: User = Depends(get_current_user),
):
    """Mark a single notification as read."""
    try:
        n = await Notification.get(PydanticObjectId(notification_id))
    except Exception:
        n = None
    if not n or n.user_id != str(current_user.id):
        raise HTTPException(status_code=404, detail="Notification not found.")
    n.is_read = True
    await n.save()
    return {"success": True}


@router.put("/read-all")
async def mark_all_notifications_read(current_user: User = Depends(get_current_user)):
    """Mark all notifications for the current user as read."""
    await Notification.find(
        Notification.user_id == str(current_user.id),
        Notification.is_read == False,
    ).update({"$set": {"is_read": True}})
    return {"success": True}

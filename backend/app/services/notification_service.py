"""
AgriConnect AI - Notification Helper Service
Creates persistent MongoDB notification records and emits real-time WebSocket pushes.
"""

from datetime import datetime, timezone
from typing import Optional
from app.models.notification import Notification
from app.core.websocket_manager import manager


async def create_and_send_notification(
    user_id: str,
    title: str,
    message: str,
    notif_type: str,
    reference_id: Optional[str] = None,
    reference_type: Optional[str] = None,
) -> Notification:
    """Save a notification to MongoDB and push it in real time via WebSocket."""
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        type=notif_type,
        reference_id=reference_id,
        reference_type=reference_type,
        is_read=False,
        created_at=datetime.now(timezone.utc),
    )
    await notif.insert()

    await manager.send_to_user(
        user_id,
        {
            "type": "notification",
            "notification": {
                "id": str(notif.id),
                "user_id": notif.user_id,
                "title": notif.title,
                "message": notif.message,
                "type": notif.type,
                "reference_id": notif.reference_id,
                "reference_type": notif.reference_type,
                "is_read": notif.is_read,
                "created_at": notif.created_at.isoformat(),
            },
        },
    )
    return notif

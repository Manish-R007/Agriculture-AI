"""
AgriConnect AI - Real-Time Farmer-Buyer Chat Routes
Persists messages in MongoDB and pushes instantly via WebSockets.
"""

from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from beanie import PydanticObjectId

from app.core.security import get_current_user
from app.core.websocket_manager import manager
from app.models.chat import ChatMessage
from app.models.user import User

router = APIRouter()


class SendMessageRequest(BaseModel):
    receiver_id: str
    message: str = Field(..., min_length=1, max_length=5000)
    product_id: Optional[str] = None


@router.post("/send")
async def send_chat_message(
    payload: SendMessageRequest,
    current_user: User = Depends(get_current_user),
):
    """Send a real-time message to another user and save to MongoDB."""
    if payload.receiver_id == str(current_user.id):
        raise HTTPException(status_code=400, detail="Cannot send a message to yourself.")

    try:
        receiver = await User.get(PydanticObjectId(payload.receiver_id))
    except Exception:
        receiver = None
    if not receiver:
        raise HTTPException(status_code=404, detail="Recipient user not found.")

    now = datetime.now(timezone.utc)
    msg = ChatMessage(
        sender_id=str(current_user.id),
        receiver_id=payload.receiver_id,
        message=payload.message.strip(),
        message_type="text",
        is_read=False,
        product_id=payload.product_id,
        created_at=now,
    )
    await msg.insert()

    serialized = {
        "id": str(msg.id),
        "sender_id": msg.sender_id,
        "sender_name": current_user.business_name or current_user.full_name,
        "receiver_id": msg.receiver_id,
        "message": msg.message,
        "message_type": msg.message_type,
        "is_read": msg.is_read,
        "product_id": msg.product_id,
        "created_at": msg.created_at.isoformat(),
    }

    await manager.send_to_user(
        payload.receiver_id,
        {"type": "chat_message", "message": serialized},
    )
    return serialized


@router.get("/conversations")
async def list_chat_conversations(current_user: User = Depends(get_current_user)):
    """List unique chat partners with last message and unread counts."""
    uid = str(current_user.id)
    messages = (
        await ChatMessage.find(
            {"$or": [{"sender_id": uid}, {"receiver_id": uid}]}
        )
        .sort("-created_at")
        .to_list()
    )

    partners = {}
    for m in messages:
        other_id = m.receiver_id if m.sender_id == uid else m.sender_id
        if other_id not in partners:
            partners[other_id] = {
                "user_id": other_id,
                "last_message": m.message,
                "last_at": m.created_at,
                "unread_count": 0,
            }
        if m.receiver_id == uid and not m.is_read:
            partners[other_id]["unread_count"] += 1

    # Enrich with user names/roles
    result = []
    for other_id, info in partners.items():
        try:
            u = await User.get(PydanticObjectId(other_id))
        except Exception:
            u = None
        if u:
            info["full_name"] = u.business_name or u.full_name
            info["role"] = u.role
            info["profile_image"] = u.profile_image
            result.append(info)
    return result


@router.get("/messages/{other_user_id}")
async def get_chat_history(
    other_user_id: str,
    current_user: User = Depends(get_current_user),
):
    """Fetch chat messages between current user and another user, marking incoming as read."""
    uid = str(current_user.id)
    messages = (
        await ChatMessage.find(
            {
                "$or": [
                    {"sender_id": uid, "receiver_id": other_user_id},
                    {"sender_id": other_user_id, "receiver_id": uid},
                ]
            }
        )
        .sort("+created_at")
        .to_list()
    )

    # Mark incoming unread messages as read
    await ChatMessage.find(
        ChatMessage.sender_id == other_user_id,
        ChatMessage.receiver_id == uid,
        ChatMessage.is_read == False,
    ).update({"$set": {"is_read": True}})

    return [
        {
            "id": str(m.id),
            "sender_id": m.sender_id,
            "receiver_id": m.receiver_id,
            "message": m.message,
            "is_read": m.is_read,
            "product_id": m.product_id,
            "created_at": m.created_at,
        }
        for m in messages
    ]

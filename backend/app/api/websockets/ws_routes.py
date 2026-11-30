"""
WebSocket routes for real-time features.
Handles: bidding rooms, notifications, chat messaging.
Will be fully implemented in Phase 6 (bidding) and Phase 14 (notifications/chat).
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from app.core.websocket_manager import manager
from app.core.security import decode_token

router = APIRouter()


@router.websocket("/ws/{user_id}")
async def websocket_endpoint(websocket: WebSocket, user_id: str, token: str = Query(None)):
    """
    Main WebSocket endpoint for user-specific real-time updates.
    Sends: notifications, bid updates, chat messages, wallet updates.
    """
    # Validate token
    if token:
        try:
            payload = decode_token(token)
            if payload.get("sub") != user_id:
                await websocket.close(code=4001)
                return
        except Exception:
            await websocket.close(code=4001)
            return

    await manager.connect_user(websocket, user_id)
    try:
        while True:
            data = await websocket.receive_json()
            # Handle incoming messages (e.g., join bidding room)
            action = data.get("action")

            if action == "join_bidding":
                product_id = data.get("product_id")
                if product_id:
                    await manager.join_bidding_room(websocket, product_id)
                    count = manager.get_bidding_room_count(product_id)
                    await manager.broadcast_to_bidding_room(product_id, {
                        "type": "bidding_room_update",
                        "product_id": product_id,
                        "viewers": count,
                    })

            elif action == "leave_bidding":
                product_id = data.get("product_id")
                if product_id:
                    manager.leave_bidding_room(websocket, product_id)

            elif action == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        manager.disconnect_user(websocket, user_id)
        # Clean up bidding rooms
    except Exception:
        manager.disconnect_user(websocket, user_id)

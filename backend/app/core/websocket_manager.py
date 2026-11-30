"""
AgriConnect AI - WebSocket Connection Manager
Manages real-time connections for bidding, notifications, and chat.
"""

from typing import Dict, Set
from fastapi import WebSocket
import json


class ConnectionManager:
    """Manages WebSocket connections for real-time features."""

    def __init__(self):
        # user_id -> set of WebSocket connections (supports multiple tabs)
        self._user_connections: Dict[str, Set[WebSocket]] = {}
        # product_id -> set of WebSocket connections (for live bidding rooms)
        self._bidding_rooms: Dict[str, Set[WebSocket]] = {}

    async def connect_user(self, websocket: WebSocket, user_id: str):
        """Register a user's WebSocket connection."""
        await websocket.accept()
        if user_id not in self._user_connections:
            self._user_connections[user_id] = set()
        self._user_connections[user_id].add(websocket)

    def disconnect_user(self, websocket: WebSocket, user_id: str):
        """Remove a user's WebSocket connection."""
        if user_id in self._user_connections:
            self._user_connections[user_id].discard(websocket)
            if not self._user_connections[user_id]:
                del self._user_connections[user_id]

    async def join_bidding_room(self, websocket: WebSocket, product_id: str):
        """Add a connection to a product's bidding room."""
        if product_id not in self._bidding_rooms:
            self._bidding_rooms[product_id] = set()
        self._bidding_rooms[product_id].add(websocket)

    def leave_bidding_room(self, websocket: WebSocket, product_id: str):
        """Remove a connection from a bidding room."""
        if product_id in self._bidding_rooms:
            self._bidding_rooms[product_id].discard(websocket)
            if not self._bidding_rooms[product_id]:
                del self._bidding_rooms[product_id]

    async def send_to_user(self, user_id: str, message: dict):
        """Send a message to all connections of a specific user."""
        if user_id in self._user_connections:
            dead_connections = set()
            for ws in self._user_connections[user_id]:
                try:
                    await ws.send_json(message)
                except Exception:
                    dead_connections.add(ws)
            # Clean up dead connections
            for ws in dead_connections:
                self._user_connections[user_id].discard(ws)

    async def broadcast_to_bidding_room(self, product_id: str, message: dict):
        """Broadcast a message to all users in a bidding room."""
        if product_id in self._bidding_rooms:
            dead_connections = set()
            for ws in self._bidding_rooms[product_id]:
                try:
                    await ws.send_json(message)
                except Exception:
                    dead_connections.add(ws)
            for ws in dead_connections:
                self._bidding_rooms[product_id].discard(ws)

    async def broadcast_to_all(self, message: dict):
        """Broadcast to all connected users."""
        for user_id in list(self._user_connections.keys()):
            await self.send_to_user(user_id, message)

    def get_bidding_room_count(self, product_id: str) -> int:
        """Get number of users watching a bidding room."""
        return len(self._bidding_rooms.get(product_id, set()))

    def get_online_users_count(self) -> int:
        """Get total number of online users."""
        return len(self._user_connections)


# Singleton instance
manager = ConnectionManager()

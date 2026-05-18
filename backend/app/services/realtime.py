from collections import defaultdict
import logging

from fastapi import WebSocket


logger = logging.getLogger("socialsync.realtime")


class ConnectionManager:
    def __init__(self) -> None:
        self.user_connections: dict[str, list[WebSocket]] = defaultdict(list)

    async def connect(self, user_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.user_connections[user_id].append(websocket)
        logger.info("WebSocket connected for user_id=%s active=%s", user_id, len(self.user_connections[user_id]))

    def disconnect(self, user_id: str, websocket: WebSocket) -> None:
        connections = self.user_connections.get(user_id, [])
        if websocket in connections:
            connections.remove(websocket)
        if not connections and user_id in self.user_connections:
            self.user_connections.pop(user_id, None)
        logger.info("WebSocket disconnected for user_id=%s remaining=%s", user_id, len(self.user_connections.get(user_id, [])))

    async def send_to_user(self, user_id: str, payload: dict) -> None:
        for connection in list(self.user_connections.get(user_id, [])):
            try:
                await connection.send_json(payload)
            except Exception:
                logger.warning("Dropping stale websocket for user_id=%s", user_id, exc_info=True)
                self.disconnect(user_id, connection)

    async def broadcast_to_users(self, user_ids: list[str], payload: dict) -> None:
        for user_id in user_ids:
            await self.send_to_user(user_id, payload)

    def online_users(self) -> list[str]:
        return list(self.user_connections.keys())

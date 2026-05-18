from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect, status
import logging
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.core.rate_limit import RateLimitMiddleware
from app.core.security import extract_subject
from app.database import close_mongo_connection, connect_to_mongo, get_database
from app.repositories import (
    add_group_member,
    create_direct_message,
    create_group_message,
    get_group_by_id,
    get_user_by_id,
    serialize_group,
    serialize_message,
    serialize_user,
)
from app.routers.auth import router as auth_router
from app.routers.groups import router as groups_router
from app.routers.messages import router as messages_router
from app.routers.users import router as users_router
from app.services.realtime import ConnectionManager

# ---------------- SETTINGS ----------------
settings = get_settings()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s"
)
logger = logging.getLogger("socialsync.main")

app = FastAPI(title=settings.app_name)
manager = ConnectionManager()

# ---------------- CORS FIX (IMPORTANT) ----------------
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------- RATE LIMIT ----------------
app.add_middleware(RateLimitMiddleware)

# ---------------- ROUTERS ----------------
app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(users_router, prefix=settings.api_prefix)
app.include_router(groups_router, prefix=settings.api_prefix)
app.include_router(messages_router, prefix=settings.api_prefix)

# ---------------- STARTUP ----------------
@app.on_event("startup")
async def startup_event() -> None:
    logger.info("Starting SocialSync API")
    await connect_to_mongo()
    logger.info("MongoDB connected")
    logger.info("SocialSync API startup complete")

# ---------------- SHUTDOWN ----------------
@app.on_event("shutdown")
async def shutdown_event() -> None:
    await close_mongo_connection()
    logger.info("SocialSync API shutdown complete")

# ---------------- HEALTH CHECK ----------------
@app.get("/health")
async def health():
    return {"status": "ok"}

# ---------------- ROOT ----------------
@app.get("/")
async def root():
    return {"message": "SocialSync API running"}

# ---------------- EXCEPTION HANDLER ----------------
@app.exception_handler(HTTPException)
async def http_exception_handler(_, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

# ---------------- WEBSOCKET ----------------
@app.websocket("/ws/chat/{user_id}")
async def websocket_chat(websocket: WebSocket, user_id: str, token: str = Query(...)):

    subject = extract_subject(token)
    if subject is None or subject != user_id:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    db = get_database()
    user = await get_user_by_id(db, user_id)
    if user is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await manager.connect(user_id, websocket)

    await manager.send_to_user(user_id, {
        "event": "connected",
        "payload": {
            "user": serialize_user(user),
            "online_users": manager.online_users()
        }
    })

    try:
        while True:
            data = await websocket.receive_json()
            event = data.get("event")
            payload = data.get("payload", {})

            if event == "send_message":
                await handle_send_message(user_id, payload)

            elif event == "join_group":
                await handle_join_group(user_id, payload)

            elif event == "typing":
                await handle_typing(user_id, payload)

            else:
                await websocket.send_json({
                    "event": "error",
                    "payload": {"message": "Unsupported event"}
                })

    except WebSocketDisconnect:
        manager.disconnect(user_id, websocket)

# ---------------- MESSAGE HANDLER ----------------
async def handle_send_message(user_id: str, payload: dict):

    db = get_database()
    content = str(payload.get("content", "")).strip()

    if not content:
        return

    receiver_id = payload.get("receiver_id")
    group_id = payload.get("group_id")

    # Group message
    if group_id:
        group = await get_group_by_id(db, group_id)
        if group is None:
            return

        members = [str(m) for m in group.get("members", [])]

        if user_id not in members:
            return

        message = await create_group_message(db, user_id, group_id, content)
        serialized = serialize_message(message)

        await manager.broadcast_to_users(members, {
            "event": "receive_message",
            "payload": serialized
        })
        return

    # Direct message
    if receiver_id:
        message = await create_direct_message(db, user_id, receiver_id, content)
        serialized = serialize_message(message)

        await manager.broadcast_to_users([user_id, receiver_id], {
            "event": "receive_message",
            "payload": serialized
        })

# ---------------- JOIN GROUP ----------------
async def handle_join_group(user_id: str, payload: dict):

    db = get_database()
    group_id = payload.get("group_id")

    if not group_id:
        return

    group = await get_group_by_id(db, group_id)
    if group is None:
        return

    if group["is_public"] or user_id in [str(m) for m in group.get("members", [])]:
        await add_group_member(db, group_id, user_id)

        updated = await get_group_by_id(db, group_id)

        if updated:
            await manager.send_to_user(user_id, {
                "event": "group_joined",
                "payload": serialize_group(updated)
            })

# ---------------- TYPING ----------------
async def handle_typing(user_id: str, payload: dict):

    target_user_id = payload.get("receiver_id")
    group_id = payload.get("group_id")

    if target_user_id:
        await manager.send_to_user(target_user_id, {
            "event": "typing",
            "payload": {"user_id": user_id}
        })

    elif group_id:
        db = get_database()
        group = await get_group_by_id(db, group_id)

        if group is None:
            return

        recipients = [
            str(m) for m in group.get("members", [])
            if str(m) != user_id
        ]

        await manager.broadcast_to_users(recipients, {
            "event": "typing",
            "payload": {"user_id": user_id}
        })
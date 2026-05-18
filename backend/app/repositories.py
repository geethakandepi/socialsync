from datetime import datetime, timezone

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorDatabase


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def object_id(value: str) -> ObjectId:
    return ObjectId(value)


def serialize_user(user: dict) -> dict:
    return {
        "id": str(user["_id"]),
        "username": user["username"],
        "email": user["email"],
        "created_at": user["created_at"],
    }


def serialize_group(group: dict) -> dict:
    return {
        "id": str(group["_id"]),
        "name": group["name"],
        "description": group.get("description"),
        "members": [str(member_id) for member_id in group.get("members", [])],
        "admin_id": str(group["admin_id"]),
        "is_public": group["is_public"],
        "created_at": group["created_at"],
    }


def serialize_message(message: dict) -> dict:
    return {
        "id": str(message["_id"]),
        "sender_id": str(message["sender_id"]),
        "receiver_id": str(message["receiver_id"]) if message.get("receiver_id") else None,
        "group_id": str(message["group_id"]) if message.get("group_id") else None,
        "content": message["content"],
        "created_at": message["created_at"],
        "read_by": [str(member_id) for member_id in message.get("read_by", [])],
    }


async def get_user_by_email(db: AsyncIOMotorDatabase, email: str) -> dict | None:
    return await db.users.find_one({"email": email.lower()})


async def get_user_by_username(db: AsyncIOMotorDatabase, username: str) -> dict | None:
    return await db.users.find_one({"username": username.lower()})


async def get_user_by_id(db: AsyncIOMotorDatabase, user_id: str) -> dict | None:
    return await db.users.find_one({"_id": object_id(user_id)})


async def create_user(db: AsyncIOMotorDatabase, username: str, email: str, password_hash: str) -> dict:
    document = {
        "username": username.lower(),
        "email": email.lower(),
        "password_hash": password_hash,
        "created_at": now_utc(),
    }
    result = await db.users.insert_one(document)
    document["_id"] = result.inserted_id
    return document


async def search_users(db: AsyncIOMotorDatabase, query: str, limit: int = 20) -> list[dict]:
    cursor = db.users.find(
        {"$or": [{"username": {"$regex": query, "$options": "i"}}, {"email": {"$regex": query, "$options": "i"}}]}
    ).limit(limit)
    return [serialize_user(user) async for user in cursor]


async def create_group(db: AsyncIOMotorDatabase, name: str, description: str | None, admin_id: str, is_public: bool) -> dict:
    document = {
        "name": name,
        "description": description,
        "members": [object_id(admin_id)],
        "admin_id": object_id(admin_id),
        "is_public": is_public,
        "created_at": now_utc(),
    }
    result = await db.groups.insert_one(document)
    document["_id"] = result.inserted_id
    return document


async def get_group_by_id(db: AsyncIOMotorDatabase, group_id: str) -> dict | None:
    return await db.groups.find_one({"_id": object_id(group_id)})


async def list_public_groups(db: AsyncIOMotorDatabase, limit: int = 50) -> list[dict]:
    cursor = db.groups.find({"is_public": True}).sort("created_at", -1).limit(limit)
    return [serialize_group(group) async for group in cursor]


async def add_group_member(db: AsyncIOMotorDatabase, group_id: str, member_id: str) -> dict | None:
    await db.groups.update_one({"_id": object_id(group_id)}, {"$addToSet": {"members": object_id(member_id)}})
    return await get_group_by_id(db, group_id)


async def remove_group_member(db: AsyncIOMotorDatabase, group_id: str, member_id: str) -> dict | None:
    await db.groups.update_one({"_id": object_id(group_id)}, {"$pull": {"members": object_id(member_id)}})
    return await get_group_by_id(db, group_id)


async def create_direct_message(db: AsyncIOMotorDatabase, sender_id: str, receiver_id: str, content: str) -> dict:
    document = {
        "sender_id": object_id(sender_id),
        "receiver_id": object_id(receiver_id),
        "group_id": None,
        "content": content,
        "created_at": now_utc(),
        "read_by": [object_id(sender_id)],
    }
    result = await db.messages.insert_one(document)
    document["_id"] = result.inserted_id
    return document


async def create_group_message(db: AsyncIOMotorDatabase, sender_id: str, group_id: str, content: str) -> dict:
    document = {
        "sender_id": object_id(sender_id),
        "receiver_id": None,
        "group_id": object_id(group_id),
        "content": content,
        "created_at": now_utc(),
        "read_by": [object_id(sender_id)],
    }
    result = await db.messages.insert_one(document)
    document["_id"] = result.inserted_id
    return document


async def get_direct_messages(db: AsyncIOMotorDatabase, user_id: str, peer_id: str, skip: int = 0, limit: int = 20) -> tuple[list[dict], int]:
    query = {
        "$or": [
            {"sender_id": object_id(user_id), "receiver_id": object_id(peer_id)},
            {"sender_id": object_id(peer_id), "receiver_id": object_id(user_id)},
        ],
    }
    total = await db.messages.count_documents(query)
    cursor = db.messages.find(query).sort("created_at", -1).skip(skip).limit(limit)
    return [serialize_message(message) async for message in cursor], total


async def get_group_messages(db: AsyncIOMotorDatabase, group_id: str, skip: int = 0, limit: int = 20) -> tuple[list[dict], int]:
    query = {"group_id": object_id(group_id)}
    total = await db.messages.count_documents(query)
    cursor = db.messages.find(query).sort("created_at", -1).skip(skip).limit(limit)
    return [serialize_message(message) async for message in cursor], total


async def mark_message_read(db: AsyncIOMotorDatabase, message_id: str, user_id: str) -> None:
    await db.messages.update_one({"_id": object_id(message_id)}, {"$addToSet": {"read_by": object_id(user_id)}})

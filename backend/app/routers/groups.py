from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.deps import get_current_user, get_current_user_public, get_db
from app.repositories import add_group_member, create_group, get_group_by_id, list_public_groups, remove_group_member, serialize_group
from app.schemas import GroupCreate, GroupMemberUpdate

router = APIRouter(prefix="/groups", tags=["groups"])


@router.get("/public", response_model=list[dict])
async def public_groups(db: AsyncIOMotorDatabase = Depends(get_db), _current_user: dict = Depends(get_current_user_public)):
    return await list_public_groups(db)


@router.post("", response_model=dict)
async def create_new_group(payload: GroupCreate, db: AsyncIOMotorDatabase = Depends(get_db), current_user: dict = Depends(get_current_user)):
    group = await create_group(db, payload.name, payload.description, str(current_user["_id"]), payload.is_public)
    return serialize_group(group)


@router.get("/{group_id}", response_model=dict)
async def get_group(group_id: str, db: AsyncIOMotorDatabase = Depends(get_db), _current_user: dict = Depends(get_current_user_public)):
    group = await get_group_by_id(db, group_id)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")
    return serialize_group(group)


@router.post("/{group_id}/join", response_model=dict)
async def join_group(group_id: str, db: AsyncIOMotorDatabase = Depends(get_db), current_user: dict = Depends(get_current_user)):
    group = await get_group_by_id(db, group_id)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")
    if not group["is_public"] and str(current_user["_id"]) not in [str(member_id) for member_id in group.get("members", [])]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Private groups require an invitation")
    updated = await add_group_member(db, group_id, str(current_user["_id"]))
    return serialize_group(updated) if updated else {}


@router.post("/{group_id}/members", response_model=dict)
async def add_member(group_id: str, payload: GroupMemberUpdate, db: AsyncIOMotorDatabase = Depends(get_db), current_user: dict = Depends(get_current_user)):
    group = await get_group_by_id(db, group_id)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")
    if str(group["admin_id"]) != str(current_user["_id"]):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admin can manage members")
    updated = await add_group_member(db, group_id, payload.member_id)
    return serialize_group(updated) if updated else {}


@router.delete("/{group_id}/members/{member_id}", response_model=dict)
async def remove_member(group_id: str, member_id: str, db: AsyncIOMotorDatabase = Depends(get_db), current_user: dict = Depends(get_current_user)):
    group = await get_group_by_id(db, group_id)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")
    if str(group["admin_id"]) != str(current_user["_id"]):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only admin can manage members")
    updated = await remove_group_member(db, group_id, member_id)
    return serialize_group(updated) if updated else {}

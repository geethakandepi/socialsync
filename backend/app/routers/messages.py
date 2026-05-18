from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.deps import get_current_user, get_db
from app.repositories import get_direct_messages, get_group_by_id, get_group_messages

router = APIRouter(prefix="/messages", tags=["messages"])


@router.get("/direct/{peer_id}", response_model=dict)
async def direct_history(
    peer_id: str,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncIOMotorDatabase = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    items, total = await get_direct_messages(db, str(current_user["_id"]), peer_id, skip=skip, limit=limit)
    return {"items": items, "total": total, "skip": skip, "limit": limit}


@router.get("/group/{group_id}", response_model=dict)
async def group_history(
    group_id: str,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncIOMotorDatabase = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    group = await get_group_by_id(db, group_id)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found")
    if str(current_user["_id"]) not in [str(member_id) for member_id in group.get("members", [])] and not group["is_public"]:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not a member of this group")
    items, total = await get_group_messages(db, group_id, skip=skip, limit=limit)
    return {"items": items, "total": total, "skip": skip, "limit": limit}

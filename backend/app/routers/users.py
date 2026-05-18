from fastapi import APIRouter, Depends, HTTPException, Query, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.deps import get_current_user_public, get_db
from app.repositories import get_user_by_id, search_users, serialize_user

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=list[dict])
async def list_users(
    query: str = Query(default="", max_length=64),
    db: AsyncIOMotorDatabase = Depends(get_db),
    _current_user: dict = Depends(get_current_user_public),
):
    if not query.strip():
        return []
    return await search_users(db, query.strip())


@router.get("/me", response_model=dict)
async def me(current_user: dict = Depends(get_current_user_public)):
    return current_user


@router.get("/{user_id}", response_model=dict)
async def get_user(
    user_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    _current_user: dict = Depends(get_current_user_public),
):
    user = await get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return serialize_user(user)

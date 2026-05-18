from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import extract_subject
from app.database import get_database_dependency
from app.repositories import get_user_by_id, serialize_user

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


async def get_db(db: AsyncIOMotorDatabase = Depends(get_database_dependency)) -> AsyncIOMotorDatabase:
    return db


async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncIOMotorDatabase = Depends(get_db)) -> dict:
    user_id = extract_subject(token)
    if user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    user = await get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    return user


async def get_current_user_public(current_user: dict = Depends(get_current_user)) -> dict:
    return serialize_user(current_user)

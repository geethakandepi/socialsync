from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.security import create_access_token, hash_password, verify_password
from app.deps import get_current_user_public, get_db
from app.repositories import create_user, get_user_by_email, serialize_user
from app.schemas import Token, UserCreate, UserLogin

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=dict)
async def register(payload: UserCreate, db: AsyncIOMotorDatabase = Depends(get_db)):
    existing_email = await get_user_by_email(db, payload.email)
    if existing_email:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    password_hash = hash_password(payload.password)
    user = await create_user(db, payload.username, payload.email, password_hash)
    token = create_access_token(str(user["_id"]))
    return {"user": serialize_user(user), "token": Token(access_token=token).model_dump()}


@router.post("/login", response_model=dict)
async def login(payload: UserLogin, db: AsyncIOMotorDatabase = Depends(get_db)):
    user = await get_user_by_email(db, payload.email)
    if user is None or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    token = create_access_token(str(user["_id"]))
    return {"user": serialize_user(user), "token": Token(access_token=token).model_dump()}


@router.get("/me", response_model=dict)
async def me(current_user: dict = Depends(get_current_user_public)):
    return current_user

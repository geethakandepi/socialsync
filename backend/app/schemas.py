from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserPublic(BaseModel):
    id: str
    username: str
    email: EmailStr
    created_at: datetime


class GroupCreate(BaseModel):
    name: str = Field(min_length=2, max_length=64)
    description: str | None = Field(default=None, max_length=280)
    is_public: bool = True


class GroupPublic(BaseModel):
    id: str
    name: str
    description: str | None = None
    members: list[str]
    admin_id: str
    is_public: bool
    created_at: datetime


class GroupMemberUpdate(BaseModel):
    member_id: str


class DirectMessageCreate(BaseModel):
    receiver_id: str
    content: str = Field(min_length=1, max_length=4000)


class GroupMessageCreate(BaseModel):
    group_id: str
    content: str = Field(min_length=1, max_length=4000)


class MessagePublic(BaseModel):
    id: str
    sender_id: str
    receiver_id: str | None = None
    group_id: str | None = None
    content: str
    created_at: datetime
    read_by: list[str] = []


class PaginatedMessages(BaseModel):
    items: list[MessagePublic]
    total: int
    skip: int
    limit: int

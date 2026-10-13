from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator
from typing import Literal
from app.models.user import TargetLevelEnum

class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    target_level: TargetLevelEnum = TargetLevelEnum.Beginner
    avatar_url: Optional[str] = None

class UserCreate(UserBase):
    password: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserUpdateLevel(BaseModel):
    target_level: TargetLevelEnum

class UserPreferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    full_name: str = Field(min_length=1, max_length=100)
    target_level: TargetLevelEnum
    goal: Literal["communication", "work", "study"]
    daily_minutes: int = Field(ge=5, le=60)

    @field_validator("full_name", mode="before")
    @classmethod
    def trim_name(cls, value):
        return value.strip() if isinstance(value, str) else value

class UserResponse(UserBase):
    id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

class UserPreferencesResponse(BaseModel):
    user: UserResponse
    goal: Literal["communication", "work", "study"]
    daily_minutes: int

class TokenPayload(BaseModel):
    sub: Optional[str] = None
    exp: Optional[int] = None


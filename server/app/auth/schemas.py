from pydantic import BaseModel, EmailStr
from typing import Optional
from app.schemas.user import UserOut


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut

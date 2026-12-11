"""
backend/models/auth_schemas.py

Pydantic schemas for authentication and user endpoints.
These are request/response shapes only — ORM models live in models/models.py.
"""




from typing import Optional
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field

from backend.models.models import UserRole


# ---------------------------------------------------------------------------
# Register / Login
# ---------------------------------------------------------------------------

class UserBase(BaseModel):
    email: EmailStr
    password: str

class UserRegister(UserBase):
    name: str = Field(..., min_length=1, max_length=50)


class UserLogin(UserBase):
    pass 


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None
    token_type: str = "bearer"


class TokenUser(BaseModel):
    """Stateless user principal extracted from a verified access JWT."""

    id: int
    role: UserRole

    model_config = {"frozen": True}


class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str = "user"

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Password reset  (wired up later)
# ---------------------------------------------------------------------------

class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8)
    
class VerifyEmailRequest(BaseModel):
    token: str

class RefreshTokenRequest(BaseModel):
    refresh_token: Optional[str] = None




class MessageResponse(BaseModel):
    message: str

class OAuthProfile(BaseModel):
    provider_id: str
    email: str
    name: str
    avatar_url: str | None


class UserQuotaResponse(BaseModel):
    role: str
    queries_used: int
    query_limit: Optional[int] = None
    queries_remaining: Optional[int] = None
    research_used: int = 0
    research_limit: Optional[int] = None
    research_remaining: Optional[int] = None
    reset_at: datetime

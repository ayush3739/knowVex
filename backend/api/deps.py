"""
backend/api/deps.py

FastAPI dependency functions.
Import these with Depends() in route handlers.
"""

from typing import Annotated

from sqlalchemy import select
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services.security import decode_token
from backend.db.base import get_db
from backend.models.auth_schemas import TokenUser
from backend.models.models import User, UserRole
from backend.core.config import settings
from backend.services.quota_service import check_and_consume_quota,check_document_upload_quota,check_and_consume_research_quota



# Tells FastAPI where clients send their token.
# tokenUrl is used only for the OpenAPI docs "Authorize" button.

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

_ROLE_BY_NAME = {
    "user": UserRole.USER,
    "pro": UserRole.PRO,
    "admin": UserRole.ADMIN,
}


def _parse_token_role(raw_role: object) -> UserRole | None:
    if not isinstance(raw_role, str):
        return None
    return _ROLE_BY_NAME.get(raw_role.strip().lower())


async def get_token_user(
    token: Annotated[str, Depends(oauth2_scheme)],
) -> TokenUser:
    """
    Verify the Bearer JWT cryptographically and return (id, role) with zero DB queries.
    Use this for high-frequency endpoints; use get_current_user only when fresh DB fields are needed.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_token(token, "access")
    if payload is None:
        raise credentials_exception
    try:
        user_id = int(payload.get("sub"))
    except (TypeError, ValueError):
        raise credentials_exception

    role = _parse_token_role(payload.get("role"))
    if role is None:
        raise credentials_exception

    return TokenUser(id=user_id, role=role)


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    """
    Decode the Bearer token and return the matching User ORM object.
    Raises HTTP 401 if the token is missing, expired, or the user no longer exists.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_token(token,"access")
    if payload is None:
        raise credentials_exception
    try:
        user_id = int(payload.get("sub"))
    except :
        raise credentials_exception
    
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None:
        raise credentials_exception

    return user



async def require_query_quota(
    current_user: TokenUser = Depends(get_token_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Pre-flight guard: blocks if daily quota is exceeded."""
    await check_and_consume_quota(user=current_user, db=db)


async def require_document_quota(
    current_user: TokenUser = Depends(get_token_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await check_document_upload_quota(user=current_user, db=db)


async def require_research_quota(
    current_user: TokenUser = Depends(get_token_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await check_and_consume_research_quota(user=current_user, db=db)

# Re-export get_db so routes only need to import from deps
__all__ = ["get_db", "get_current_user", "get_token_user", "TokenUser", "oauth2_scheme", "require_query_quota"]
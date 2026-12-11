from datetime import timedelta

import pytest
from fastapi import HTTPException

from backend.api.deps import TokenUser, get_token_user
from backend.models.models import UserRole
from backend.services.security import (
    create_access_token,
    decode_token,
    validate_password,
)


def test_created_access_token_can_be_decoded():
    payload = decode_token(create_access_token(user_id=42, role="user"))
    assert payload is not None
    assert int(payload["sub"]) == 42


def test_expired_access_token_is_rejected():
    expired_token = create_access_token(user_id=42, role="user", expires_delta=timedelta(seconds=-1))
    assert decode_token(expired_token) is None


def test_password_requires_minimum_length():
    with pytest.raises(ValueError, match="at least"):
        validate_password("too-short")


def test_password_rejects_bcrypt_overflow():
    with pytest.raises(ValueError, match="72 bytes"):
        validate_password("a" * 73)


@pytest.mark.anyio
async def test_get_token_user_extracts_id_and_role_without_db():
    token = create_access_token(user_id=7, role=UserRole.PRO.value)
    user = await get_token_user(token=token)
    assert user == TokenUser(id=7, role=UserRole.PRO)


@pytest.mark.anyio
async def test_get_token_user_rejects_invalid_role():
    token = create_access_token(user_id=7, role="superuser")
    with pytest.raises(HTTPException) as exc:
        await get_token_user(token=token)
    assert exc.value.status_code == 401


@pytest.mark.anyio
async def test_get_token_user_rejects_expired_token():
    token = create_access_token(user_id=7, role="user", expires_delta=timedelta(seconds=-1))
    with pytest.raises(HTTPException) as exc:
        await get_token_user(token=token)
    assert exc.value.status_code == 401

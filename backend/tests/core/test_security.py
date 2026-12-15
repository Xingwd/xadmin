import time
from datetime import datetime, timezone

import jwt
import pytest

from app.core.config import settings
from app.core.permissions import (
    SYSTEM_PERMISSION_CODES,
    SYSTEM_PERMISSIONS,
    PermissionCode,
    get_permission_spec,
)
from app.core.security import (
    ALGORITHM,
    create_access_token,
    decode_token,
    get_password_hash,
    password_hash,
    verify_password,
)


def test_get_password_hash() -> None:
    password = "testpassword123"
    hashed = get_password_hash(password)
    assert hashed != password
    assert isinstance(hashed, str)
    assert len(hashed) > 0


def test_verify_password_correct() -> None:
    password = "testpassword123"
    hashed = get_password_hash(password)
    verified, _ = verify_password(password, hashed)
    assert verified is True


def test_verify_password_incorrect() -> None:
    password = "testpassword123"
    hashed = get_password_hash(password)
    verified, _ = verify_password("wrongpassword", hashed)
    assert verified is False


def test_verify_password_with_bcrypt_hash() -> None:
    password = "testpassword123"
    bcrypt_hash = password_hash.hash(password)
    verified, _ = verify_password(password, bcrypt_hash)
    assert verified is True


def test_verify_password_returns_updated_hash() -> None:
    password = "testpassword123"
    hashed = get_password_hash(password)
    verified, updated_hash = verify_password(password, hashed)
    assert verified is True
    assert updated_hash is None


def test_create_access_token_contains_identity_only() -> None:
    subject = "user123"
    token = create_access_token(subject)
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    assert payload["sub"] == subject
    assert "exp" in payload
    # 权限不再写入 token
    assert "scopes" not in payload


def test_access_token_expiry() -> None:
    token = create_access_token("user123")
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[ALGORITHM])
    exp_timestamp = payload["exp"]
    now_timestamp = int(time.time())
    expected_exp = now_timestamp + settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    assert abs(exp_timestamp - expected_exp) < 10


def test_decode_token() -> None:
    subject = "user123"
    token = create_access_token(subject)
    decoded = decode_token(token)
    assert decoded["sub"] == subject
    assert "exp" in decoded


def test_decode_token_invalid() -> None:
    with pytest.raises(jwt.exceptions.InvalidTokenError):
        decode_token("invalid.token.here")


def test_decode_token_wrong_secret() -> None:
    token = jwt.encode(
        {"sub": "user123", "exp": datetime.now(timezone.utc)},
        "wrong_secret",
        algorithm=ALGORITHM,
    )
    with pytest.raises(jwt.exceptions.InvalidTokenError):
        decode_token(token)


class TestPermissionRegistry:
    def test_codes_follow_three_segments(self) -> None:
        for spec in SYSTEM_PERMISSIONS:
            assert spec.code.value.count(":") == 2

    def test_registry_has_no_duplicates(self) -> None:
        codes = [spec.code.value for spec in SYSTEM_PERMISSIONS]
        assert len(codes) == len(set(codes))
        assert set(codes) == set(SYSTEM_PERMISSION_CODES)

    def test_get_permission_spec(self) -> None:
        spec = get_permission_spec(PermissionCode.SYSTEM_USER_READ.value)
        assert spec is not None
        assert spec.title
        assert spec.menu_code == "system.users"

    def test_get_unknown_permission_spec(self) -> None:
        assert get_permission_spec("nope:nope:nope") is None

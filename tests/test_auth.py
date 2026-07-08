import pytest
from datetime import datetime, timedelta, timezone

from src.core.auth import (
    authenticate_user,
    create_access_token,
    create_refresh_token,
    verify_token,
    hash_password,
    verify_password,
)


class TestAuth:
    def test_hash_and_verify(self):
        hashed = hash_password("test_password")
        assert verify_password("test_password", hashed)
        assert not verify_password("wrong", hashed)

    def test_authenticate_user_invalid(self):
        result = authenticate_user("unknown", "pass")
        assert result is None

    def test_create_access_token(self):
        token = create_access_token("testuser", role="admin")
        assert isinstance(token, str)
        assert len(token) > 20

    def test_create_refresh_token(self):
        token = create_refresh_token("testuser")
        assert isinstance(token, str)

    def test_verify_valid_token(self):
        token = create_access_token("testuser", role="admin")
        payload = verify_token(token)
        assert payload.sub == "testuser"
        assert payload.role == "admin"

    def test_verify_refresh_token(self):
        token = create_refresh_token("testuser")
        payload = verify_token(token)
        assert payload.sub == "testuser"
        assert payload.role == "refresh"

    def test_verify_expired_token(self, monkeypatch):
        monkeypatch.setattr("src.core.auth.settings.jwt_secret", "test_secret")
        from jose import jwt
        expired = jwt.encode(
            {
                "sub": "testuser",
                "exp": datetime.now(timezone.utc) - timedelta(hours=1),
                "role": "admin",
            },
            "test_secret",
            algorithm="HS256",
        )
        from src.core.auth import verify_token
        with pytest.raises(Exception):
            verify_token(expired)

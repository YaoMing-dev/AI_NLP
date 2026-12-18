"""Auth helpers, settings guard and SSRF guard (no database needed)."""
import asyncio

import jwt
import pytest

from app import auth
from app.config import Settings
from app.utils.url_guard import UnsafeURLError, assert_public_http_url

# Real hash written by the previous passlib 1.7.4 + bcrypt 4.0.1 stack (scripts/seed_admin.py, "admin123").
LEGACY_PASSLIB_HASH = "$2b$12$okbeH6QT2LxnBGSKkWq7w.O23JCnM.3Z/BJkmA3WquRZsV5/93Cl."


def test_tokens_signed_with_configured_secret():
    token = auth.create_access_token({"sub": "user-1"})
    assert jwt.decode(token, auth.settings.SECRET_KEY, algorithms=["HS256"])["sub"] == "user-1"
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(token, "dev-secret-key-change-in-production", algorithms=["HS256"])


def test_password_roundtrip_and_legacy_hash():
    h = auth.hash_password("mật khẩu đúng")
    assert auth.verify_password("mật khẩu đúng", h)
    assert not auth.verify_password("sai", h)
    assert auth.verify_password("admin123", LEGACY_PASSLIB_HASH)
    assert not auth.verify_password("admin124", LEGACY_PASSLIB_HASH)
    assert not auth.verify_password("x", "not-a-bcrypt-hash")


def test_overlong_password_is_rejected_not_truncated():
    with pytest.raises(Exception) as exc:
        auth.hash_password("ư" * 40)  # 80 bytes in UTF-8
    assert getattr(exc.value, "status_code", None) == 400


@pytest.mark.parametrize("secret", ["change-this-in-production", "short"])
def test_production_rejects_weak_secret(secret):
    with pytest.raises(ValueError):
        Settings(DATABASE_URL="postgresql+asyncpg://x", SECRET_KEY=secret, ENVIRONMENT="production")


def test_development_allows_any_secret():
    Settings(DATABASE_URL="postgresql+asyncpg://x", SECRET_KEY="dev", ENVIRONMENT="development")


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:8000/api/health",
    "http://localhost/",
    "http://10.0.0.5/",
    "http://192.168.1.1/",
    "http://169.254.169.254/latest/meta-data/",
    "http://[::1]/",
    "file:///etc/passwd",
    "ftp://example.com/",
])
def test_url_guard_blocks_internal_targets(url):
    with pytest.raises(UnsafeURLError):
        asyncio.run(assert_public_http_url(url))


def test_url_guard_allows_public_ip():
    asyncio.run(assert_public_http_url("https://1.1.1.1/"))

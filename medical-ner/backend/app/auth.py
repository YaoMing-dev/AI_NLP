from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.config import settings
from app.database import get_db
from app.models.user import User

# Tokens are signed with the configured SECRET_KEY (.env / docker-compose).
# Previously this read an unset JWT_SECRET_KEY and fell back to a hard-coded
# public string, so anyone could forge tokens.
SECRET_KEY = settings.SECRET_KEY
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 hours
VALID_ROLES = {"admin", "chuyen_gia", "reviewer"}
BCRYPT_MAX_BYTES = 72

bearer_scheme = HTTPBearer()


def parse_roles(raw: str | None) -> list[str]:
    values = [x.strip() for x in (raw or "").split(",") if x.strip()]
    roles = [x for x in values if x in VALID_ROLES]
    if not roles:
        return ["chuyen_gia"]
    return list(dict.fromkeys(roles))


def normalize_roles(roles: list[str] | None) -> list[str]:
    if not roles:
        return ["chuyen_gia"]
    normalized = [r.strip() for r in roles if r and r.strip()]
    invalid = [r for r in normalized if r not in VALID_ROLES]
    if invalid:
        raise HTTPException(status_code=400, detail=f"Role không hợp lệ: {invalid}")
    deduped = list(dict.fromkeys(normalized))
    return deduped or ["chuyen_gia"]


def roles_to_csv(roles: list[str]) -> str:
    return ",".join(normalize_roles(roles))


def has_role(user: User, role: str) -> bool:
    return role in parse_roles(user.role)


def hash_password(password: str) -> str:
    raw = password.encode("utf-8")
    if len(raw) > BCRYPT_MAX_BYTES:
        # bcrypt only uses the first 72 bytes; refuse instead of silently truncating.
        # Vietnamese characters take 2-3 bytes each in UTF-8.
        raise HTTPException(status_code=400, detail="Mật khẩu quá dài (tối đa 72 byte UTF-8)")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    if not plain or not hashed:
        return False
    # Hashes created by the old passlib/bcrypt stack silently used only the first
    # 72 bytes, so verify the same prefix to keep existing accounts working.
    raw = plain.encode("utf-8")[:BCRYPT_MAX_BYTES]
    try:
        return bcrypt.checkpw(raw, hashed.encode("ascii"))
    except ValueError:
        return False  # malformed / non-bcrypt hash


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Token không hợp lệ") from None
    user_id = payload.get("sub")
    if not user_id or not isinstance(user_id, str):
        raise HTTPException(status_code=401, detail="Token không hợp lệ")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=401, detail="Người dùng không tồn tại")
    if not user.is_active:
        raise HTTPException(status_code=401, detail="Tài khoản đã bị vô hiệu hóa")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if not has_role(user, "admin"):
        raise HTTPException(status_code=403, detail="Chỉ admin mới có quyền này")
    return user



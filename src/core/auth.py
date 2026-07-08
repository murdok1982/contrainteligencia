from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel

from src.utils.config import settings

security = HTTPBearer(auto_error=False)
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 15
REFRESH_TOKEN_EXPIRE_DAYS = 7


class TokenPayload(BaseModel):
    sub: str
    exp: datetime
    role: str = "viewer"
    jti: str = ""


class UserCredentials(BaseModel):
    username: str
    password: str


_admin_users: dict[str, str] = {}
_master_key_set = False
_usados_jti: set[str] = set()


def _ensure_master_key():
    global _master_key_set
    if not _master_key_set and settings.security_key:
        partes = settings.security_key.split(":", 1)
        if len(partes) == 2:
            _admin_users[partes[0]] = partes[1]
        _master_key_set = True


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def _hashear_si_plano(password: str) -> str:
    if password.startswith("$2"):
        return password
    return hash_password(password)


def authenticate_user(username: str, password: str) -> Optional[str]:
    _ensure_master_key()
    stored = _admin_users.get(username)
    if not stored:
        return None
    if stored.startswith("$2"):
        if not verify_password(password, stored):
            return None
    else:
        hasheado = _hashear_si_plano(password)
        if stored != hasheado and stored != password:
            return None
        if stored == password and not stored.startswith("$2"):
            _admin_users[username] = _hashear_si_plano(password)
    return username


def _generar_jti() -> str:
    import secrets
    return secrets.token_hex(16)


def create_access_token(username: str, role: str = "viewer") -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = TokenPayload(sub=username, exp=expire, role=role, jti=_generar_jti())
    return jwt.encode(payload.model_dump(), settings.jwt_secret, algorithm=ALGORITHM)


def create_refresh_token(username: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    payload = TokenPayload(sub=username, exp=expire, role="refresh", jti=_generar_jti())
    return jwt.encode(payload.model_dump(), settings.jwt_secret, algorithm=ALGORITHM)


def verify_token(token: str) -> TokenPayload:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM])
        tp = TokenPayload(**payload)
        if tp.jti and tp.jti in _usados_jti:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token ya fue utilizado",
            )
        if tp.role == "refresh":
            _usados_jti.add(tp.jti)
        return tp
    except HTTPException:
        raise
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
        )


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> TokenPayload:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autenticación requerida",
        )
    payload = verify_token(credentials.credentials)
    if payload.role == "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de refresh no válido para acceso",
        )
    return payload


async def optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> Optional[TokenPayload]:
    if not credentials:
        return None
    try:
        return verify_token(credentials.credentials)
    except HTTPException:
        return None

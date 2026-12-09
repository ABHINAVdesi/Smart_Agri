import hashlib
import hmac
import secrets
import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import UserSession


password_hasher = PasswordHasher()
# Verifying a dummy hash for unknown usernames reduces timing differences that
# could otherwise make account enumeration easier.
DUMMY_PASSWORD_HASH = password_hasher.hash("not-a-real-user-password")
settings = get_settings()
SESSION_COOKIE = "sa_session"
CSRF_COOKIE = "sa_csrf"
SESSION_HOURS = 12
CSRF_SECONDS = 60 * 60

# This in-process limiter is suitable for a local demo. A multi-worker deployment
# should use a shared store such as Redis so all API instances share the limit.
_attempts: dict[str, deque[float]] = defaultdict(deque)
_attempts_lock = threading.Lock()
ATTEMPT_WINDOW_SECONDS = 15 * 60
MAX_ATTEMPTS_PER_WINDOW = 12


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def new_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def csrf_cookie_options() -> dict:
    return {
        "httponly": False,
        "secure": settings.auth_cookie_secure,
        "samesite": "lax",
        "path": "/",
        "max_age": CSRF_SECONDS,
    }


def session_cookie_options() -> dict:
    return {
        "httponly": True,
        "secure": settings.auth_cookie_secure,
        "samesite": "lax",
        "path": "/api",
        "max_age": SESSION_HOURS * 60 * 60,
    }


def require_same_origin(request: Request) -> None:
    if request.headers.get("origin") not in settings.origins:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin is not allowed.",
        )


def require_csrf(request: Request) -> None:
    require_same_origin(request)
    cookie_token = request.cookies.get(CSRF_COOKIE, "")
    header_token = request.headers.get("x-csrf-token", "")
    if not cookie_token or not header_token or not hmac.compare_digest(cookie_token, header_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Security token missing or invalid. Refresh and try again.",
        )


def enforce_auth_rate_limit(request: Request, action: str) -> None:
    client_ip = request.client.host if request.client else "unknown"
    key = f"{action}:{client_ip}"
    now = time.monotonic()
    cutoff = now - ATTEMPT_WINDOW_SECONDS
    with _attempts_lock:
        if len(_attempts) > 2048:
            stale_keys = [
                old_key
                for old_key, queue in _attempts.items()
                if not queue or queue[-1] < cutoff
            ]
            for stale_key in stale_keys:
                _attempts.pop(stale_key, None)
        attempts = _attempts[key]
        while attempts and attempts[0] < cutoff:
            attempts.popleft()
        if len(attempts) >= MAX_ATTEMPTS_PER_WINDOW:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many attempts. Please wait and try again.",
                headers={"Retry-After": str(ATTEMPT_WINDOW_SECONDS)},
            )
        attempts.append(now)


def create_user_session(db: Session, user_id: int) -> str:
    raw_token = new_session_token()
    db.add(
        UserSession(
            user_id=user_id,
            token_hash=hash_session_token(raw_token),
            expires_at=datetime.utcnow() + timedelta(hours=SESSION_HOURS),
        )
    )
    db.commit()
    return raw_token

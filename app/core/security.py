import hashlib
import secrets
from datetime import timedelta
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.dialects.mysql import insert
from app.core.models import User, UserSession, RateLimit, utcnow

hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)

def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()

def new_token() -> str:
    return secrets.token_urlsafe(32)

def verify_password(password: str, encoded: str) -> bool:
    try:
        return hasher.verify(encoded, password)
    except (VerifyMismatchError, VerificationError):
        return False

def issue_session(db, user_id: int, ttl: int):
    token = new_token()
    db.add(UserSession(user_id=user_id, token_hash=digest(token), expires_at=utcnow() + timedelta(seconds=ttl)))
    db.flush()
    return token

def get_session(db, token: str | None):
    if not token:
        return None
    session = db.scalar(select(UserSession).where(UserSession.token_hash == digest(token), UserSession.revoked_at.is_(None), UserSession.expires_at > utcnow()))
    if session:
        session.last_activity_at = utcnow()
    return session

def revoke_sessions(db, user_id: int):
    db.execute(update(UserSession).where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None)).values(revoked_at=utcnow()))

def csrf_token(request):
    token = request.cookies.get("devhub_csrf")
    return token if token and len(token) >= 32 else new_token()

def require_csrf(request, form):
    cookie = request.cookies.get("devhub_csrf", "")
    submitted = str(form.get("csrf_token", ""))
    if not cookie or not secrets.compare_digest(cookie, submitted):
        raise HTTPException(400, "csrf_invalid")

def limit_request(db, key: str, maximum: int, seconds: int):
    hashed = digest(key)
    now = utcnow()
    statement = insert(RateLimit).values(key_hash=hashed, window_start=now, count=0)
    db.execute(statement.on_duplicate_key_update(count=RateLimit.count))
    row = db.get(RateLimit, hashed, with_for_update=True)
    if (now - row.window_start).total_seconds() >= seconds:
        row.window_start, row.count = now, 1
    else:
        if row.count >= maximum:
            raise HTTPException(429, "rate_limited")
        row.count += 1

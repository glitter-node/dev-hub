import hashlib
import hmac
import secrets
from datetime import timedelta
from urllib.parse import urlsplit
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.dialects.mysql import insert
from app.core.models import UserSession, RateLimit, utcnow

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
    nonce = request.cookies.get("devhub_csrf", "")
    if len(nonce) < 32 or len(nonce) > 128:
        nonce = new_token()
    secret = request.app.state.settings.secret_key.get_secret_value().encode()
    session = request.cookies.get(request.app.state.settings.session_cookie_name, "")
    signature = hmac.new(secret, f"{nonce}:{session}".encode(), hashlib.sha256).hexdigest()
    return nonce, signature

def require_csrf(request, form):
    cookie = request.cookies.get("devhub_csrf", "")
    submitted = str(form.get("csrf_token", ""))
    nonce, expected = csrf_token(request)
    if not cookie or nonce != cookie or not secrets.compare_digest(expected, submitted):
        raise HTTPException(400, "csrf_invalid")
    origin = request.headers.get("origin")
    if origin:
        parsed = urlsplit(origin)
        request_origin = f"{request.url.scheme}://{request.url.netloc}"
        configured = urlsplit(request.app.state.settings.base_url)
        configured_origin = f"{configured.scheme}://{configured.netloc}"
        if origin == "null":
            same_origin_fetch = request.headers.get("sec-fetch-site") == "same-origin"
            trusted_host = request.url.hostname in request.app.state.settings.allowed_hosts
            if not same_origin_fetch or not trusted_host:
                raise HTTPException(400, "csrf_invalid")
        elif parsed.scheme not in ("http", "https") or origin not in {request_origin, configured_origin}:
            raise HTTPException(400, "csrf_invalid")
    if request.headers.get("sec-fetch-site") == "cross-site":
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
            retry = max(1, seconds - int((now - row.window_start).total_seconds()))
            raise HTTPException(429, "rate_limited", headers={"Retry-After": str(retry)})
        row.count += 1

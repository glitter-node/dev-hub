import hashlib
import hmac
import secrets
import re
from threading import BoundedSemaphore
from contextlib import contextmanager
from datetime import timedelta
from urllib.parse import unquote, urlsplit
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError, VerificationError
from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.dialects.mysql import insert
from app.core.models import UserSession, RateLimit, utcnow

hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
DUMMY_PASSWORD_HASH = "$argon2id$v=19$m=65536,t=3,p=2$AAAAAAAAAAAAAAAAAAAAAA$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
SESSION_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}\Z")
PASSWORD_SLOTS = BoundedSemaphore(2)

def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()

def new_token() -> str:
    return secrets.token_urlsafe(32)

@contextmanager
def password_slot():
    if not PASSWORD_SLOTS.acquire(timeout=2):
        raise HTTPException(503, "request_failed", headers={"Retry-After": "5"})
    try:
        yield
    finally:
        PASSWORD_SLOTS.release()


def hash_password(password: str) -> str:
    with password_slot():
        return hasher.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    if not isinstance(password, str) or len(password) > 1024:
        return False
    try:
        with password_slot():
            return hasher.verify(encoded, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False

def issue_session(db, user_id: int, ttl: int):
    token = new_token()
    db.add(UserSession(user_id=user_id, token_hash=digest(token), expires_at=utcnow() + timedelta(seconds=ttl)))
    db.flush()
    return token

def session_filter(token):
    if not token or SESSION_TOKEN.fullmatch(token) is None:
        return None
    return (UserSession.token_hash == digest(token), UserSession.revoked_at.is_(None), UserSession.expires_at > utcnow())

def mark_session_activity(session, interval=300):
    now = utcnow()
    if session.last_activity_at is None or session.last_activity_at <= now - timedelta(seconds=interval):
        session.last_activity_at = now

def get_session(db, token: str | None, lock=False):
    conditions = session_filter(token)
    if conditions is None:
        return None
    query = select(UserSession).where(*conditions)
    return db.scalar(query.with_for_update().execution_options(populate_existing=True) if lock else query)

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
    if not cookie or nonce != cookie or len(submitted) != 64 or not submitted.isascii() or not secrets.compare_digest(expected, submitted):
        raise HTTPException(400, "csrf_invalid")
    origin = request.headers.get("origin")
    if origin:
        try:
            parsed = urlsplit(origin)
        except ValueError:
            raise HTTPException(400, "csrf_invalid") from None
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
    row = db.get(RateLimit, hashed, with_for_update=True, populate_existing=True)
    if (now - row.window_start).total_seconds() >= seconds:
        row.window_start, row.count = now, 1
    else:
        if row.count >= maximum:
            retry = max(1, seconds - int((now - row.window_start).total_seconds()))
            raise HTTPException(429, "rate_limited", headers={"Retry-After": str(retry)})
        row.count += 1


def identity_limit_key(settings, purpose, identity):
    key = settings.secret_key.get_secret_value().encode()
    return purpose + ":" + hmac.new(key, identity.encode(), hashlib.sha256).hexdigest()


def local_redirect(value, fallback="/"):
    raw = str(value or "")
    if len(raw) > 4096 or not raw.startswith("/") or raw.startswith("//") or "\\" in raw or any(ord(char) < 32 or ord(char) == 127 for char in raw):
        return fallback
    try:
        parsed = urlsplit(raw)
        decoded = unquote(parsed.path)
    except ValueError:
        return fallback
    if parsed.scheme or parsed.netloc or decoded.startswith("//") or "\\" in decoded or any(ord(char) < 32 or ord(char) == 127 for char in decoded):
        return fallback
    return raw

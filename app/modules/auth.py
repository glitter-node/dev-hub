import re
import smtplib
import ssl
from datetime import timedelta
from email.message import EmailMessage
from urllib.parse import quote
import logging
import anyio
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy import select, or_, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from app.core.models import User, UserProfile, UserRole, EmailVerificationToken, PasswordResetToken, EmailChangeToken, AuditLog, utcnow
from app.core.security import hasher, hash_password, verify_password, issue_session, revoke_sessions, new_token, digest, require_csrf, limit_request, get_session, DUMMY_PASSWORD_HASH, identity_limit_key, local_redirect
from app.core.theme import stored_theme_hue
from app.core.web import CATALOG, locale_for, render
from app.core.public_beta import matching_policy_form, published_policies, record_acceptance, registration_available

log = logging.getLogger(__name__)

def send_mail(settings, recipient, subject, body):
    if not settings.smtp_host or not settings.smtp_from_address:
        raise RuntimeError("SMTP is not configured")
    if any("\r" in value or "\n" in value for value in (recipient, subject, settings.smtp_from_name, settings.smtp_from_address)):
        raise ValueError("Invalid mail header")
    message = EmailMessage()
    message["From"] = f"{settings.smtp_from_name} <{settings.smtp_from_address}>"
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
        if settings.smtp_starttls:
            smtp.starttls(context=ssl.create_default_context())
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password.get_secret_value())
        smtp.send_message(message)

def setup(templates, settings, factory):
    router = APIRouter(include_in_schema=False)

    async def parse_form(request: Request):
        return await request.form()

    def client_host(request: Request) -> str:
        address = getattr(request.state, "client_ip", None)
        if address is None:
            raise HTTPException(400, "client_address_unavailable")
        return address

    def page(request, name, extra=None, status=200):
        with factory() as db:
            return render(templates, request, settings, db, name, extra, status)

    @router.get("/register")
    def register_page(request: Request):
        if not registration_available(settings):
            return page(request, "beta_registration_closed.html", status=503)
        return page(request, "form.html", {"kind": "register"})

    @router.post("/register")
    def register(request: Request):
        if not registration_available(settings):
            raise HTTPException(503, "registration_closed")
        if settings.auth_email_verification_required and not (settings.smtp_host and settings.smtp_from_address):
            raise HTTPException(503, "email_unavailable")
        form = anyio.from_thread.run(parse_form, request)
        require_csrf(request, form)
        published = published_policies(settings)
        if settings.service_policies_enabled and not matching_policy_form(form, published):
            return page(request, "form.html", {"kind": "register", "error": "beta_policy_changed"}, 409)
        username = str(form.get("username", "")).strip().lower()
        email = str(form.get("email", "")).strip().lower()
        display_name = str(form.get("display_name", "")).strip()
        password = str(form.get("password", ""))
        if not re.fullmatch(r"[a-z0-9_]{3,40}", username) or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254 or not 1 <= len(display_name) <= 100 or not 12 <= len(password) <= 1024 or password != form.get("confirm_password") or form.get("terms") != "on" or form.get("privacy") != "on":
            return page(request, "form.html", {"kind": "register", "error": "invalid_input"}, 422)
        with factory.begin() as db:
            limit_request(db, f"register:{client_host(request)}", 5, 3600)
        encoded = hash_password(password)
        with factory() as db:
            with db.begin():
                token = None
                user = User(username=username, email=email, password_hash=encoded, status="pending" if settings.auth_email_verification_required else "active")
                db.add(user)
                try:
                    db.flush()
                except IntegrityError:
                    db.rollback()
                    return page(request, "form.html", {"kind": "register", "error": "account_exists"}, 409)
                db.add(UserProfile(user_id=user.id, display_name=display_name, locale=locale_for(request, settings), terms_version=settings.terms_version, privacy_version=settings.privacy_version, consented_at=utcnow()))
                db.add(UserRole(user_id=user.id, role_id=1))
                if published:
                    record_acceptance(db, user.id, published)
                if settings.auth_email_verification_required:
                    token = new_token()
                    db.add(EmailVerificationToken(user_id=user.id, token_hash=digest(token), expires_at=utcnow() + timedelta(seconds=settings.auth_verification_ttl_seconds)))
        if token is not None:
            try:
                words = CATALOG[locale_for(request, settings)]
                send_mail(settings, email, words["mail_verify_subject"], words["mail_verify_body"].format(url=f"{settings.base_url}/verify-email?token={quote(token)}"))
            except Exception as exc:
                log.error("Verification email delivery failed: %s", type(exc).__name__)
                return page(request, "form.html", {"kind": "register", "error": "email_failed"}, 503)
        return RedirectResponse("/login?notice=registered", 303)

    @router.get("/login")
    def login_page(request: Request):
        return page(request, "form.html", {"kind": "login"})

    @router.post("/login")
    def login(request: Request):
        form = anyio.from_thread.run(parse_form, request)
        require_csrf(request, form)
        identity = str(form.get("identity", "")).strip().lower()
        password = str(form.get("password", ""))
        profile_preferences = None
        with factory.begin() as db:
            limit_request(db, f"login:{client_host(request)}", 10, 900)
        if len(identity) > 254 or len(password) > 1024:
            return page(request, "form.html", {"kind": "login", "error": "invalid_credentials"}, 401)
        with factory.begin() as db:
            limit_request(db, identity_limit_key(settings, "login-identity", identity), 30, 900)
        with factory() as db:
            candidate = db.execute(select(User.id, User.password_hash).where(or_(User.username == identity, User.email == identity))).first()
        encoded = candidate.password_hash if candidate else DUMMY_PASSWORD_HASH
        valid = verify_password(password, encoded)
        if not candidate or not valid:
            with factory.begin() as db:
                db.add(AuditLog(action="auth.failed"))
            return page(request, "form.html", {"kind": "login", "error": "invalid_credentials"}, 401)
        replacement = hash_password(password) if hasher.check_needs_rehash(encoded) else None
        with factory.begin() as db:
            user = db.scalar(select(User).options(selectinload(User.profile)).where(User.id == candidate.id).with_for_update())
            if not user or user.password_hash != encoded or identity not in (user.username, user.email) or user.status != "active" or (settings.auth_email_verification_required and not user.email_verified_at):
                db.add(AuditLog(action="auth.failed"))
                token = None
            else:
                if replacement:
                    user.password_hash = replacement
                old_session = get_session(db, request.cookies.get(settings.session_cookie_name))
                if old_session:
                    old_session.revoked_at = utcnow()
                token = issue_session(db, user.id, settings.session_ttl_seconds)
                user.last_login_at = utcnow()
                db.add(AuditLog(actor_id=user.id, action="auth.login", target_type="user", target_id=user.id))
                if user.profile is not None:
                    profile_preferences = (user.profile.locale, user.profile.theme, stored_theme_hue(user.profile.theme_hue))
        if token is None:
            return page(request, "form.html", {"kind": "login", "error": "invalid_credentials"}, 401)
        destination = local_redirect(form.get("next", "/dashboard"), "/dashboard")
        response = RedirectResponse(destination, 303)
        response.delete_cookie("devhub_csrf", path="/", secure=settings.app_env == "production", httponly=True, samesite="lax")
        response.set_cookie(settings.session_cookie_name, token, max_age=settings.session_ttl_seconds, secure=settings.app_env == "production", httponly=True, samesite="lax", path="/")
        if profile_preferences is not None:
            locale, theme, hue = profile_preferences
            response.set_cookie("devhub_locale", locale, secure=settings.app_env == "production", httponly=True, samesite="lax", path="/", max_age=31536000)
            response.set_cookie("devhub_theme", theme, secure=settings.app_env == "production", httponly=True, samesite="lax", path="/", max_age=31536000)
            if hue is None:
                response.delete_cookie("devhub_hue", path="/")
            else:
                response.set_cookie("devhub_hue", str(hue), secure=settings.app_env == "production", httponly=True, samesite="lax", path="/", max_age=31536000)
        return response

    @router.post("/logout")
    def logout(request: Request):
        form = anyio.from_thread.run(parse_form, request)
        require_csrf(request, form)
        with factory.begin() as db:
            session = get_session(db, request.cookies.get(settings.session_cookie_name))
            if session:
                session.revoked_at = utcnow()
                db.add(AuditLog(actor_id=session.user_id, action="auth.logout"))
        response = RedirectResponse("/", 303)
        response.delete_cookie(settings.session_cookie_name, path="/", secure=settings.app_env == "production", httponly=True, samesite="lax")
        response.delete_cookie("devhub_csrf", path="/", secure=settings.app_env == "production", httponly=True, samesite="lax")
        return response

    @router.get("/verify-email")
    def verify_page(request: Request):
        return page(request, "form.html", {"kind": "verify", "token": request.query_params.get("token", "")})

    @router.post("/verify-email")
    def verify(request: Request):
        form = anyio.from_thread.run(parse_form, request)
        require_csrf(request, form)
        with factory.begin() as db:
            limit_request(db, f"verify:{client_host(request)}", 10, 3600)
        token_hash = digest(str(form.get("token", "")))
        with factory() as db:
            user_id = db.scalar(select(EmailVerificationToken.user_id).where(EmailVerificationToken.token_hash == token_hash, EmailVerificationToken.consumed_at.is_(None), EmailVerificationToken.expires_at > utcnow()))
        if user_id is None:
            raise HTTPException(400, "token_invalid")
        with factory.begin() as db:
            user = db.get(User, user_id, with_for_update=True)
            token = db.scalar(select(EmailVerificationToken).where(EmailVerificationToken.token_hash == token_hash, EmailVerificationToken.user_id == user_id).with_for_update())
            if not user or user.status not in {"pending", "active"} or not token or token.consumed_at or token.expires_at <= utcnow():
                raise HTTPException(400, "token_invalid")
            now = utcnow()
            db.execute(update(EmailVerificationToken).where(EmailVerificationToken.user_id == user.id, EmailVerificationToken.consumed_at.is_(None)).values(consumed_at=now))
            user.email_verified_at = now
            if user.status == "pending":
                user.status = "active"
            db.add(AuditLog(actor_id=user.id, action="email.verified"))
        return RedirectResponse("/login?notice=verified", 303)

    @router.post("/resend-verification")
    def resend(request: Request):
        form = anyio.from_thread.run(parse_form, request)
        require_csrf(request, form)
        email = str(form.get("email", "")).strip().lower()
        token = None
        recipient_locale = None
        with factory.begin() as db:
            limit_request(db, f"resend:{client_host(request)}", 5, 3600)
        if len(email) > 254:
            return RedirectResponse("/login?notice=email_requested", 303)
        with factory.begin() as db:
            limit_request(db, identity_limit_key(settings, "resend-identity", email), 5, 3600)
        with factory.begin() as db:
            user = db.scalar(select(User).where(User.email == email, User.status == "pending").with_for_update())
            if user:
                token = new_token()
                recipient_locale = user.profile.locale if user.profile else None
                db.add(EmailVerificationToken(user_id=user.id, token_hash=digest(token), expires_at=utcnow() + timedelta(seconds=settings.auth_verification_ttl_seconds)))
        if token is not None:
            try:
                words = CATALOG[recipient_locale] if recipient_locale in CATALOG else CATALOG[locale_for(request, settings)]
                send_mail(settings, email, words["mail_verify_subject"], words["mail_verify_body"].format(url=f"{settings.base_url}/verify-email?token={quote(token)}"))
            except Exception as exc:
                log.error("Verification email delivery failed: %s", type(exc).__name__)
        return RedirectResponse("/login?notice=email_requested", 303)

    @router.get("/forgot-password")
    def forgot_page(request: Request):
        return page(request, "form.html", {"kind": "forgot"})

    @router.post("/forgot-password")
    def forgot(request: Request):
        form = anyio.from_thread.run(parse_form, request)
        require_csrf(request, form)
        email = str(form.get("email", "")).strip().lower()
        token = None
        recipient_locale = None
        with factory.begin() as db:
            limit_request(db, f"reset:{client_host(request)}", 5, 3600)
        if len(email) > 254:
            return RedirectResponse("/login?notice=email_requested", 303)
        with factory.begin() as db:
            limit_request(db, identity_limit_key(settings, "reset-identity", email), 5, 3600)
        with factory.begin() as db:
            user = db.scalar(select(User).where(User.email == email, User.status == "active").with_for_update())
            if user:
                token = new_token()
                recipient_locale = user.profile.locale if user.profile else None
                db.add(PasswordResetToken(user_id=user.id, token_hash=digest(token), expires_at=utcnow() + timedelta(seconds=settings.auth_password_reset_ttl_seconds)))
        if token is not None:
            try:
                words = CATALOG[recipient_locale] if recipient_locale in CATALOG else CATALOG[locale_for(request, settings)]
                send_mail(settings, email, words["mail_reset_subject"], words["mail_reset_body"].format(url=f"{settings.base_url}/reset-password?token={quote(token)}"))
            except Exception as exc:
                log.error("Password reset email delivery failed: %s", type(exc).__name__)
        return RedirectResponse("/login?notice=email_requested", 303)

    @router.get("/reset-password")
    def reset_page(request: Request):
        return page(request, "form.html", {"kind": "reset", "token": request.query_params.get("token", "")})

    @router.post("/reset-password")
    def reset(request: Request):
        form = anyio.from_thread.run(parse_form, request)
        require_csrf(request, form)
        with factory.begin() as db:
            limit_request(db, f"reset-submit:{client_host(request)}", 10, 3600)
        password = str(form.get("password", ""))
        if not 12 <= len(password) <= 1024 or password != form.get("confirm_password"):
            return page(request, "form.html", {"kind": "reset", "token": form.get("token", ""), "error": "invalid_input"}, 422)
        token_hash = digest(str(form.get("token", "")))
        with factory() as db:
            user_id = db.scalar(select(PasswordResetToken.user_id).where(PasswordResetToken.token_hash == token_hash, PasswordResetToken.consumed_at.is_(None), PasswordResetToken.expires_at > utcnow()))
        if user_id is None:
            raise HTTPException(400, "token_invalid")
        encoded = hash_password(password)
        with factory.begin() as db:
            user = db.get(User, user_id, with_for_update=True)
            token = db.scalar(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash, PasswordResetToken.user_id == user_id).with_for_update())
            if not user or user.status != "active" or not token or token.consumed_at or token.expires_at <= utcnow():
                raise HTTPException(400, "token_invalid")
            now = utcnow()
            db.execute(update(PasswordResetToken).where(PasswordResetToken.user_id == user.id, PasswordResetToken.consumed_at.is_(None)).values(consumed_at=now))
            db.execute(update(EmailChangeToken).where(EmailChangeToken.user_id == user.id, EmailChangeToken.consumed_at.is_(None)).values(consumed_at=now))
            user.password_hash = encoded
            revoke_sessions(db, user.id)
            db.add(AuditLog(actor_id=user.id, action="password.reset"))
        return RedirectResponse("/login?notice=password_changed", 303)
    return router

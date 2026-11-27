"""Remove expired authentication records after the configured retention window."""

from datetime import timedelta

from sqlalchemy import delete

from app.core.config import get_settings
from app.core.database import make_engine, session_factory
from app.core.models import EmailChangeToken, EmailVerificationToken, PasswordResetToken, RateLimit, UserSession, utcnow


def main() -> None:
    engine = make_engine(get_settings())
    try:
        now = utcnow()
        with session_factory(engine).begin() as db:
            db.execute(delete(UserSession).where(UserSession.expires_at < now - timedelta(days=30)))
            db.execute(delete(EmailVerificationToken).where(EmailVerificationToken.expires_at < now - timedelta(days=30)))
            db.execute(delete(PasswordResetToken).where(PasswordResetToken.expires_at < now - timedelta(days=30)))
            db.execute(delete(EmailChangeToken).where(EmailChangeToken.expires_at < now - timedelta(days=30)))
            db.execute(delete(RateLimit).where(RateLimit.window_start < now - timedelta(days=2)))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

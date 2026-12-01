import argparse
from datetime import timedelta

from sqlalchemy import delete, select

from app.core.config import get_settings
from app.core.database import make_engine, session_factory
from app.core.models import EmailChangeToken, EmailVerificationToken, PasswordResetToken, RateLimit, UserSession, utcnow


def prune(factory, model, key, timestamp, cutoff, batch_size, max_batches, apply):
    total = 0
    if not apply:
        with factory() as db:
            keys = db.scalars(select(key).where(timestamp < cutoff).order_by(timestamp, key).limit(batch_size)).all()
            return len(keys), len(keys) == batch_size
    for _ in range(max_batches):
        with factory.begin() as db:
            keys = db.scalars(select(key).where(timestamp < cutoff).order_by(timestamp, key).limit(batch_size).with_for_update()).all()
            if not keys:
                return total, False
            result = db.execute(delete(model).where(key.in_(keys), timestamp < cutoff))
            total += result.rowcount
        if len(keys) < batch_size:
            return total, False
    return total, True


def main() -> None:
    parser = argparse.ArgumentParser(description="Bounded authentication record cleanup")
    parser.add_argument("--batch-size", type=int, default=500)
    parser.add_argument("--max-batches", type=int, default=20)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.batch_size <= 5000 or not 1 <= args.max_batches <= 100:
        parser.error("Batch size must be 1-5000 and max batches 1-100")
    engine = make_engine(get_settings())
    try:
        now = utcnow()
        factory = session_factory(engine)
        tables = [(model, model.id, model.expires_at, now - timedelta(days=30)) for model in (UserSession, EmailVerificationToken, PasswordResetToken, EmailChangeToken)]
        tables.append((RateLimit, RateLimit.key_hash, RateLimit.window_start, now - timedelta(days=2)))
        for model, key, timestamp, cutoff in tables:
            total, more = prune(factory, model, key, timestamp, cutoff, args.batch_size, args.max_batches, not args.dry_run)
            print(f"{model.__tablename__}: {'preview' if args.dry_run else 'deleted'}={total}, more_possible={more}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

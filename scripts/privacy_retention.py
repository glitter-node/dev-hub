import argparse
from datetime import timedelta
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import make_engine, session_factory
from app.core.models import AuditLog, PrivacyRequest, utcnow
from app.core.production import schema_revision_matches


def main():
    parser = argparse.ArgumentParser(description="Preview or explicitly clear retained closed privacy request text")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm", default="")
    parser.add_argument("--batch-size", type=int, default=100)
    args = parser.parse_args()
    if not 1 <= args.batch_size <= 1000:
        parser.error("Batch size must be 1-1000")
    if args.apply and args.confirm != "CLEAR_CLOSED_PRIVACY_TEXT":
        parser.error("Explicit confirmation is required")
    settings = get_settings()
    days = settings.privacy_request_retention_days
    if days == 0:
        print("privacy_retention_disabled=True")
        return
    engine = make_engine(settings)
    try:
        if not schema_revision_matches(engine):
            raise RuntimeError("Database revision mismatch")
        factory = session_factory(engine)
        now = utcnow()
        query = select(PrivacyRequest).where(PrivacyRequest.status == "closed", PrivacyRequest.text_cleared_at.is_(None), PrivacyRequest.updated_at < now - timedelta(days=days)).order_by(PrivacyRequest.updated_at, PrivacyRequest.id).limit(args.batch_size)
        if not args.apply:
            with factory() as db:
                count = len(db.scalars(query.with_only_columns(PrivacyRequest.id)).all())
            print(f"eligible_in_batch={count}, more_possible={count == args.batch_size}")
            return
        with factory.begin() as db:
            rows = db.scalars(query.with_for_update()).all()
            for item in rows:
                item.body = item.response = ""
                item.text_cleared_at = item.updated_at = now
                item.revision += 1
                db.add(AuditLog(action="privacy.request.text_cleared", target_type="privacy_request", target_id=item.id, details="operator_retention"))
            count = len(rows)
        print(f"cleared_in_batch={count}, more_possible={count == args.batch_size}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

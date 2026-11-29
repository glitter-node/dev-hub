import argparse

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import make_engine, session_factory
from app.core.models import ReleaseFileCleanup
from app.modules.release_management import cleanup_keys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    settings = get_settings()
    engine = make_engine(settings)
    factory = session_factory(engine)
    try:
        with factory() as db:
            keys = db.scalars(select(ReleaseFileCleanup.storage_key).order_by(ReleaseFileCleanup.id).limit(1000)).all()
        print(f"Pending release cleanup records: {len(keys)}")
        if args.apply:
            cleanup_keys(factory, settings, keys)
            print("Cleanup attempted for pending records only")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

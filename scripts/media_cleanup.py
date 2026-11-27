import argparse

from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import make_engine, session_factory
from app.core.media import clean_retired_media
from app.core.models import MediaAsset


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    settings = get_settings()
    engine = make_engine(settings)
    factory = session_factory(engine)
    try:
        with factory() as db:
            ids = db.scalars(select(MediaAsset.id).where(MediaAsset.state == "pending_delete").order_by(MediaAsset.id).limit(1000)).all()
        print(f"Pending media cleanup records: {len(ids)}")
        if args.apply:
            for media_id in ids:
                clean_retired_media(factory, settings, media_id)
            print("Cleanup attempted for pending records only")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()

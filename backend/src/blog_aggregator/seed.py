"""`python -m blog_aggregator.seed [--fixtures]`: add the murat feed, or ingest fixtures offline."""

import argparse

from blog_aggregator.config import get_settings
from blog_aggregator.db import create_db_engine, create_session_factory
from blog_aggregator.logging_setup import configure_logging
from blog_aggregator.services.seed import SeedService


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m blog_aggregator.seed")
    parser.add_argument(
        "--fixtures", action="store_true", help="ingest tests/fixtures/feeds offline"
    )
    args = parser.parse_args()
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_dir)
    engine = create_db_engine(settings.database_url)
    with create_session_factory(engine)() as session:
        service = SeedService(session)
        if args.fixtures:
            service.seed_fixtures()
        else:
            service.seed()
    engine.dispose()


if __name__ == "__main__":
    main()

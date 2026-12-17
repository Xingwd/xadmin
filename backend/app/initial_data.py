import argparse
import logging

from sqlmodel import Session

from app.core.db import engine, init_db, reset_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def init(reset: bool = False) -> None:
    with Session(engine) as session:
        if reset:
            reset_db(session)
        else:
            init_db(session)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the database")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Clear all domain rows and restore the seed baseline",
    )
    args = parser.parse_args()

    if args.reset:
        logger.info("Resetting seed data")
        init(reset=True)
        logger.info("Seed data restored")
    else:
        logger.info("Creating initial data")
        init()
        logger.info("Initial data created")


if __name__ == "__main__":
    main()

"""Connection to PostgreSQL."""

from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session

from app.config.config import Config


class Base(DeclarativeBase):
    pass


@lru_cache
def get_engine() -> Engine:
    """Created on first use, so importing the app works without a database."""
    return create_engine(
        Config().database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )


def get_session() -> Session:
    return Session(get_engine())


def check_database() -> bool:
    """True when PostgreSQL answers a trivial query."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except (SQLAlchemyError, ValueError):
        return False

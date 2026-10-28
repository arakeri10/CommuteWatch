"""Connection to PostgreSQL."""

from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.config import Config


class Base(DeclarativeBase):
    pass


@lru_cache
def get_engine() -> Engine:
    """Created on first use, so importing the app works without a database."""
    return create_engine(Config().database_url, pool_pre_ping=True)


def get_session() -> Session:
    return Session(get_engine())
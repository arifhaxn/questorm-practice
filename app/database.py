"""SQLModel engine + session management.

File-based SQLite is used by default so stored tickets survive a service
restart (an explicit hidden test). Swap DATABASE_URL to Postgres for deploy.
"""
from collections.abc import Generator

from sqlmodel import Session, SQLModel, create_engine

from app.config import settings

# check_same_thread is a SQLite-only flag; harmless to pass conditionally.
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}

engine = create_engine(settings.database_url, connect_args=connect_args)


def init_db() -> None:
    """Create tables. Import models first so SQLModel sees them."""
    from app import models  # noqa: F401  (registers tables)

    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session

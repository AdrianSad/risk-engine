"""Database engine and request-scoped sessions."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from risk_engine import settings
from risk_engine.models import Base

engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, pool_size=10)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request. Anything not committed is rolled back on close."""
    with SessionLocal() as session:
        yield session


if __name__ == "__main__":
    Base.metadata.create_all(engine)

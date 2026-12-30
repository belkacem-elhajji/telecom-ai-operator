"""
src/db/engine.py
-----------------
SQLAlchemy engine + session factory for the telecom MySQL database.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from config import settings, logger


def _create_engine() -> Engine:
    """Build a pooled SQLAlchemy engine."""
    engine = create_engine(
        settings.sqlalchemy_url,
        pool_size=5,
        max_overflow=10,
        pool_pre_ping=True,        # heals broken connections (XAMPP restarts)
        pool_recycle=3600,
        future=True,
        echo=False,
    )
    logger.debug(f"DB engine created for {settings.mysql_host}/{settings.mysql_database}")
    return engine


engine: Engine = _create_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


@contextmanager
def session_scope() -> Iterator[Session]:
    """Context manager yielding a transactional session.

    Usage::

        with session_scope() as s:
            customer = s.query(Customer).first()
    """
    session: Session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        logger.exception("DB transaction rolled back")
        raise
    finally:
        session.close()


def healthcheck() -> bool:
    """Cheap connectivity test. Returns True if DB is reachable."""
    from sqlalchemy import text
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.error(f"DB healthcheck failed: {e}")
        return False

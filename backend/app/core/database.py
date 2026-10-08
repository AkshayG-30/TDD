"""Database connection and session management for PostgreSQL."""

from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("database")

# Create engine lazily
_engine = None
_sessionmaker = None


def get_engine():
    """Get the SQLAlchemy async engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        try:
            _engine = create_async_engine(
                settings.postgres_dsn,
                echo=False,
                future=True,
                pool_size=5,
                max_overflow=10,
            )
            logger.info(f"Initialized PostgreSQL engine for {settings.postgres_db}")
        except Exception as e:
            logger.error(f"Failed to initialize PostgreSQL engine: {e}")
    return _engine


def get_sessionmaker():
    """Get the SQLAlchemy async sessionmaker."""
    global _sessionmaker
    if _sessionmaker is None:
        engine = get_engine()
        if engine:
            _sessionmaker = async_sessionmaker(
                engine, class_=AsyncSession, expire_on_commit=False
            )
    return _sessionmaker


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Dependency to provide a database session."""
    maker = get_sessionmaker()
    if not maker:
        yield None
        return

    async with maker() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db() -> bool:
    """Initialize database tables."""
    engine = get_engine()
    if not engine:
        return False

    try:
        from app.models.db_models import Base
        async with engine.begin() as conn:
            # We don't drop tables in production, but we create missing ones
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables initialized successfully")
        return True
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        return False

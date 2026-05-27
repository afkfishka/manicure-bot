"""
database/db.py — Инициализация асинхронного движка и фабрика сессий.

Используем:
  - create_async_engine  → движок на aiosqlite
  - async_sessionmaker   → фабрика асинхронных сессий
"""

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from core.config import DATABASE_URL
from database.models import Base


# ========== Движок и фабрика сессий ==========

engine = create_async_engine(
    DATABASE_URL,
    echo=False,               # True — для SQL-логирования в dev-режиме
    future=True,
)

async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,   # Объекты доступны после commit без refresh
)


# ========== Инициализация таблиц ==========

async def create_tables() -> None:
    """
    Создаёт все таблицы, определённые в Base.metadata.
    Безопасно вызывать повторно — не удаляет существующие данные.
    """
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# ========== Dependency Injection helper ==========

async def get_session() -> AsyncSession:
    """
    Асинхронный генератор сессии.
    Используется в middleware или напрямую в хендлерах:
        async with async_session_factory() as session:
            ...
    """
    async with async_session_factory() as session:
        yield session

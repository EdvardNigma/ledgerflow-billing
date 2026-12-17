from collections.abc import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import settings

from sqlalchemy.pool import NullPool
# 1. Создаём асинхронный движок (пул подключений к PostgreSQL)
engine = create_async_engine(
    settings.database_url,
    echo=False,  # Поставь True, если захочешь видеть все SQL-запросы в терминале
    poolclass=NullPool
)

# 2. Фабрика сессий: будет выдавать по одной изолированной сессии на каждый HTTP-запрос
async_session_maker = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# 3. Базовый класс для всех будущих таблиц (моделей) базы данных
class Base(DeclarativeBase):
    pass

# 4. Зависимость (Dependency) для FastAPI: открывает сессию перед запросом и закрывает после
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_maker() as session:
        yield session

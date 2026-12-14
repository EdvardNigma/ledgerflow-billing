from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
import redis.asyncio as redis

from app.core.config import settings

app = FastAPI(title="LedgerFlow Billing API", version="0.1.0")

# Создаём асинхронный движок для проверки подключения к PostgreSQL
engine = create_async_engine(settings.database_url)


@app.get("/health")
async def health_check():
    db_status = "disconnected"
    redis_status = "disconnected"

    # 1. Проверяем PostgreSQL простым запросом SELECT 1
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
            db_status = "connected"
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"PostgreSQL error: {exc}")

    # 2. Проверяем Redis командой PING
    try:
        redis_client = redis.from_url(settings.redis_url)
        await redis_client.ping()
        await redis_client.aclose()
        redis_status = "connected"
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Redis error: {exc}")

    return {
        "status": "ok",
        "database": db_status,
        "redis": redis_status,
    }

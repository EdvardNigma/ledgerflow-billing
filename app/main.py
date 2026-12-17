import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from sqlalchemy import text
import redis.asyncio as redis

from app.api.ledger import router as ledger_router
from app.api.subscription import router as subscription_router
from app.core.config import settings
from app.core.database import engine
from app.services.worker import billing_worker_loop
from app.api.webhook import router as webhook_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Код ДО yield выполняется один раз при запуске сервера
    worker_task = asyncio.create_task(billing_worker_loop(interval_seconds=60))
    yield
    # Код ПОСЛЕ yield выполняется при остановке сервера (Ctrl + C)
    worker_task.cancel()
    try:
        await worker_task
    except asyncio.CancelledError:
        pass

app = FastAPI(title="LedgerFlow Billing API", version="0.1.0", lifespan=lifespan)

app.include_router(ledger_router)
app.include_router(subscription_router)
app.include_router(webhook_router)

@app.get("/health")
async def health_check():
    db_status = "disconnected"
    redis_status = "disconnected"

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
            db_status = "connected"
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"PostgreSQL error: {exc}")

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

import asyncio
import logging

from app.core.database import async_session_maker
from app.services.subscription import SubscriptionService

logger = logging.getLogger("ledgerflow.worker")

async def billing_worker_loop(interval_seconds: int = 60) -> None:
    logger.info("Billing background worker started (interval=%ss)", interval_seconds)
    while True:
        try:
            async with async_session_maker() as db:
                stats = await SubscriptionService.process_due_subscriptions(db)
                if stats["processed"] > 0:
                    logger.info("Billing cycle finished: %s", stats)
        except asyncio.CancelledError:
            logger.info("Billing background worker stopped")
            raise
        except Exception as exc:
            logger.exception("Error in billing worker cycle: %s", exc)

        await asyncio.sleep(interval_seconds)
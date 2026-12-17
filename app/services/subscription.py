from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ledger import Account
from app.models.subscription import Subscription
from app.schemas.ledger import TransactionRequest
from app.schemas.subscription import SubscriptionCreateRequest
from app.services.ledger import LedgerService

class SubscriptionService:
    @staticmethod
    async def create_subscription(
        db: AsyncSession, payload: SubscriptionCreateRequest
    ) -> Subscription:
        # 1. Проверяем, существует ли кошелёк
        account = await db.scalar(select(Account).where(Account.id == payload.account_id))
        if not account:
            raise HTTPException(status_code=404, detail="Account not found")

        now = datetime.now(timezone.utc)
        next_date = now + timedelta(days=payload.interval_days)

        # 2. Создаём подписку и сбрасываем в БД (flush), чтобы получить её id
        subscription = Subscription(
            account_id=payload.account_id,
            plan_name=payload.plan_name,
            amount=payload.amount,
            interval_days=payload.interval_days,
            status="active",
            next_billing_at=next_date,
        )
        db.add(subscription)
        await db.flush()

        # 3. Списываем оплату за первый период через защищённый LedgerService
        charge_payload = TransactionRequest(
            account_id=payload.account_id,
            amount=payload.amount,
            description=f"Subscription '{payload.plan_name}' initial charge",
        )
        await LedgerService.charge(
            db,
            charge_payload,
            idempotency_key=f"sub-init-{subscription.id}",
        )
        return subscription

    @staticmethod
    async def cancel_subscription(db: AsyncSession, subscription_id: int) -> Subscription:
        sub = await db.scalar(select(Subscription).where(Subscription.id == subscription_id))
        if not sub:
            raise HTTPException(status_code=404, detail="Subscription not found")

        sub.status = "canceled"
        await db.commit()
        return sub

    @staticmethod
    async def process_due_subscriptions(db: AsyncSession) -> dict:
        now = datetime.now(timezone.utc)
        stmt = select(Subscription).where(
            Subscription.status == "active",
            Subscription.next_billing_at <= now,
        )
        due_subs = list((await db.scalars(stmt)).all())

        renewed = 0
        past_due = 0

        for sub in due_subs:
            due_stamp = int(sub.next_billing_at.timestamp())
            idem_key = f"sub-renew-{sub.id}-{due_stamp}"
            charge_payload = TransactionRequest(
                account_id=sub.account_id,
                amount=sub.amount,
                description=f"Subscription '{sub.plan_name}' renewal",
            )
            try:
                await LedgerService.charge(db, charge_payload, idempotency_key=idem_key)
                sub.next_billing_at = sub.next_billing_at + timedelta(days=sub.interval_days)
                renewed += 1
            except HTTPException:
                sub.status = "past_due"
                past_due += 1

        await db.commit()
        return {"processed": len(due_subs), "renewed": renewed, "past_due": past_due}

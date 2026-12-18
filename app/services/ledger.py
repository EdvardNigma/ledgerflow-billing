import json
import uuid
from decimal import Decimal
from fastapi import HTTPException
import redis.asyncio as redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.ledger import Account, LedgerEntry
from app.models.user import User
from app.schemas.ledger import TransactionRequest, UserCreateRequest
from app.services.notifier import send_telegram_notification

class LedgerService:
    @staticmethod
    async def create_user_with_account(
        db: AsyncSession, payload: UserCreateRequest
    ) -> Account:
        existing = await db.scalar(select(User).where(User.email == payload.email))
        if existing:
            raise HTTPException(status_code=400, detail="Email already registered")

        user = User(email=payload.email, telegram_id=payload.telegram_id)
        db.add(user)
        await db.flush()

        account = Account(user_id=user.id, currency=payload.currency)
        db.add(account)
        await db.commit()
        return account

    @staticmethod
    async def deposit(
        db: AsyncSession, payload: TransactionRequest
    ) -> tuple[Account, LedgerEntry]:
        stmt = select(Account).where(Account.id == payload.account_id).with_for_update()
        account = await db.scalar(stmt)
        if not account:
            raise HTTPException(status_code=404, detail="Account not found")

        account.balance += payload.amount
        entry = LedgerEntry(
            transaction_id=uuid.uuid4(),
            account_id=account.id,
            amount=payload.amount,
            entry_type="deposit",
            description=payload.description or "Account deposit",
        )
        db.add(entry)
        await db.commit()

        user = await db.scalar(select(User).where(User.id == account.user_id))
        if user:
            await send_telegram_notification(
                user.telegram_id,
                f"💰 Пополнение счёта #{account.id}: <b>+{payload.amount} {account.currency}</b>\n"
                f"Текущий баланс: <b>{account.balance} {account.currency}</b>",)
        return account, entry

    @staticmethod
    async def get_entries(db: AsyncSession, account_id: int) -> list[LedgerEntry]:
        stmt = (
            select(LedgerEntry)
            .where(LedgerEntry.account_id == account_id)
            .order_by(LedgerEntry.created_at.desc())
        )
        result = await db.scalars(stmt)
        return list(result.all())

    @staticmethod
    async def get_entries(db: AsyncSession, account_id: int) -> list[LedgerEntry]:
        stmt = (
            select(LedgerEntry)
            .where(LedgerEntry.account_id == account_id)
            .order_by(LedgerEntry.created_at.desc())
        )
        result = await db.scalars(stmt)
        return list(result.all())

    @staticmethod
    async def charge(
        db: AsyncSession,
        payload: TransactionRequest,
        idempotency_key: str | None = None,
    ) -> dict:
        redis_client = redis.from_url(settings.redis_url)
        cache_key = f"idemp:charge:{idempotency_key}" if idempotency_key else None

        try:
            # 1. Проверяем в Redis: не проводили ли мы уже этот запрос раньше?
            if cache_key:
                cached = await redis_client.get(cache_key)
                if cached:
                    return json.loads(cached)

            # 2. Блокируем кошелёк и проверяем, хватает ли денег
            stmt = select(Account).where(Account.id == payload.account_id).with_for_update()
            account = await db.scalar(stmt)
            if not account:
                raise HTTPException(status_code=404, detail="Account not found")
            if account.balance < payload.amount:
                raise HTTPException(status_code=400, detail="Insufficient funds")

            # 3. Списываем средства и пишем проводку с отрицательной суммой (-amount)
            account.balance -= payload.amount
            entry = LedgerEntry(
                transaction_id=uuid.uuid4(),
                account_id=account.id,
                amount=-payload.amount,
                entry_type="charge",
                description=payload.description or "Service charge",
            )
            db.add(entry)
            await db.commit()

            result = {
                "transaction_id": str(entry.transaction_id),
                "account_id": account.id,
                "amount": str(payload.amount),
                "new_balance": str(account.balance),
                "entry_type": entry.entry_type,
            }

            # 4. Запоминаем результат в Redis на 24 часа (86400 секунд)
            if cache_key:
                await redis_client.set(cache_key, json.dumps(result), ex=86400)

                user = await db.scalar(select(User).where(User.id == account.user_id))
                if user:
                    await send_telegram_notification(
                        user.telegram_id,
                        f"💳 Списание со счёта #{account.id}: <b>-{payload.amount} {account.currency}</b>\n"
                        f"Остаток на счёте: <b>{account.balance} {account.currency}</b>",
                    )
            return result
        finally:
            await redis_client.aclose()

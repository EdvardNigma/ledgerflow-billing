from datetime import datetime, timedelta, timezone
import uuid
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import update

from app.core.database import async_session_maker
from app.main import app
from app.models.subscription import Subscription

@pytest.mark.asyncio
async def test_subscription_lifecycle_and_renewal():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Создаём пользователя и пополняем его счёт на 1200.00
        email = f"sub_{uuid.uuid4().hex[:8]}@example.com"
        acc_resp = await client.post("/api/v1/ledger/accounts", json={"email": email})
        account_id = acc_resp.json()["id"]
        await client.post(
            "/api/v1/ledger/deposit",
            json={"account_id": account_id, "amount": "1200.00"},
        )

        # 2. Оформляем подписку за 500.00 (сразу спишутся первые 500.00 -> остаток 700.00)
        sub_resp = await client.post(
            "/api/v1/subscriptions",
            json={
                "account_id": account_id,
                "plan_name": "Pro",
                "amount": "500.00",
                "interval_days": 30,
            },
        )
        assert sub_resp.status_code == 201
        sub_id = sub_resp.json()["id"]
        assert sub_resp.json()["status"] == "active"

        # 3. Переводим время вперёд: сдвигаем дату списания в прошлое (на 1 час назад)
        past_date = datetime.now(timezone.utc) - timedelta(hours=1)
        async with async_session_maker() as db:
            await db.execute(
                update(Subscription)
                .where(Subscription.id == sub_id)
                .values(next_billing_at=past_date)
            )
            await db.commit()

        # 4. Запускаем биллинговый цикл -> должно списаться ещё 500.00 (остаток 200.00)
        proc_resp = await client.post("/api/v1/subscriptions/process-due")
        assert proc_resp.status_code == 200
        assert proc_resp.json()["renewed"] >= 1

        # 5. Отменяем подписку и убеждаемся, что статус стал "canceled"
        cancel_resp = await client.post(f"/api/v1/subscriptions/{sub_id}/cancel")
        assert cancel_resp.status_code == 200
        assert cancel_resp.json()["status"] == "canceled"

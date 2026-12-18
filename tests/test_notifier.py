import uuid
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
import app.services.ledger as ledger_module

import random

@pytest.mark.asyncio
async def test_telegram_notifications_on_deposit_and_charge(monkeypatch):
    sent_messages: list[tuple[int | None, str]] = []

    # Функция-ловушка вместо реального запроса в Telegram API
    async def fake_send_telegram(telegram_id: int | None, text: str) -> None:
        sent_messages.append((telegram_id, text))

    # Подменяем функцию отправки внутри модуля ledger на время этого теста
    monkeypatch.setattr(ledger_module, "send_telegram_notification", fake_send_telegram)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Создаём пользователя с привязанным telegram_id
        email = f"tg_{uuid.uuid4().hex[:8]}@example.com"
        tg_id = random.randint(100_000_000, 9_999_999_999)
        acc_resp = await client.post(
            "/api/v1/ledger/accounts",
            json={"email": email, "telegram_id": tg_id, "currency": "RUB"},
        )
        assert acc_resp.status_code == 201
        account_id = acc_resp.json()["id"]

        # 2. Пополняем баланс -> должно уйти 1-е уведомление
        await client.post(
            "/api/v1/ledger/deposit",
            json={"account_id": account_id, "amount": "750.00"},
        )

        # 3. Списываем средства -> должно уйти 2-е уведомление
        await client.post(
            "/api/v1/ledger/charge",
            json={"account_id": account_id, "amount": "250.00"},
        )

    # Проверяем, что оба уведомления пойманы с правильным telegram_id и суммами
    assert len(sent_messages) == 2
    assert sent_messages[0][0] == tg_id
    assert "+750.00 RUB" in sent_messages[0][1]
    assert sent_messages[1][0] == tg_id
    assert "-250.00 RUB" in sent_messages[1][1]

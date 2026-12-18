import hashlib
import hmac
import json
import uuid
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.main import app


def sign_payload(raw_body: bytes) -> str:
    return hmac.new(
        settings.WEBHOOK_SECRET.encode(), raw_body, hashlib.sha256
    ).hexdigest()

@pytest.mark.asyncio
async def test_payment_webhook_signature_and_idempotency():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Создаём тестовый кошелёк
        email = f"wh_{uuid.uuid4().hex[:8]}@example.com"
        acc_resp = await client.post("/api/v1/ledger/accounts", json={"email": email})
        account_id = acc_resp.json()["id"]

        # 2. Готовим данные платежа в виде сырых байтов
        payload = {
            "payment_id": f"pay_{uuid.uuid4().hex[:8]}",
            "account_id": account_id,
            "amount": "500.00",
        }
        raw_body = json.dumps(payload).encode()

        # 3. Проверяем отказ (401) при поддельной подписи
        bad_resp = await client.post(
            "/api/v1/webhooks/payment",
            content=raw_body,
            headers={"X-Signature": "fake_signature", "Content-Type": "application/json"},
        )
        assert bad_resp.status_code == 401

        # 4. Отправляем запрос с правильной подписью -> баланс должен стать 500.00
        valid_sig = sign_payload(raw_body)
        headers = {"X-Signature": valid_sig, "Content-Type": "application/json"}

        ok_resp_1 = await client.post(
            "/api/v1/webhooks/payment", content=raw_body, headers=headers
        )
        assert ok_resp_1.status_code == 200
        assert ok_resp_1.json()["new_balance"] == "500.00"

        # 5. Повторяем тот же самый вебхук второй раз -> баланс остаётся 500.00 (защита Redis)
        ok_resp_2 = await client.post(
            "/api/v1/webhooks/payment", content=raw_body, headers=headers
        )
        assert ok_resp_2.status_code == 200
        assert ok_resp_2.json()["transaction_id"] == ok_resp_1.json()["transaction_id"]
        assert ok_resp_2.json()["new_balance"] == "500.00"

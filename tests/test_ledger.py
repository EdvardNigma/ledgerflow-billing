import uuid
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

@pytest.mark.asyncio
async def test_full_ledger_flow_and_idempotency():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Создаём нового пользователя с уникальным email
        unique_email = f"user_{uuid.uuid4().hex[:8]}@example.com"
        create_resp = await client.post(
            "/api/v1/ledger/accounts",
            json={"email": unique_email, "currency": "RUB"},
        )
        assert create_resp.status_code == 201
        account_id = create_resp.json()["id"]
        assert create_resp.json()["balance"] == "0.00"

        # 2. Пополняем баланс на 1000.00
        dep_resp = await client.post(
            "/api/v1/ledger/deposit",
            json={"account_id": account_id, "amount": "1000.00"},
        )
        assert dep_resp.status_code == 200
        assert dep_resp.json()["new_balance"] == "1000.00"

        # 3. Делаем ДВА одинаковых запроса на списание 400.00 с одним Idempotency-Key
        idem_key = f"idem_{uuid.uuid4().hex}"
        charge_1 = await client.post(
            "/api/v1/ledger/charge",
            headers={"Idempotency-Key": idem_key},
            json={"account_id": account_id, "amount": "400.00"},
        )
        charge_2 = await client.post(
            "/api/v1/ledger/charge",
            headers={"Idempotency-Key": idem_key},
            json={"account_id": account_id, "amount": "400.00"},
        )

        # Проверяем, что оба вернули 200, чек совпал, а деньги списались ОДИН раз (остаток 600.00)
        assert charge_1.status_code == 200
        assert charge_2.status_code == 200
        assert charge_1.json()["transaction_id"] == charge_2.json()["transaction_id"]
        assert charge_2.json()["new_balance"] == "600.00"

        # 4. Пытаемся списать больше остатка (700.00 при балансе 600.00) -> ждём отказ 400
        fail_resp = await client.post(
            "/api/v1/ledger/charge",
            json={"account_id": account_id, "amount": "700.00"},
        )
        assert fail_resp.status_code == 400
        assert fail_resp.json()["detail"] == "Insufficient funds"
        
        # 5. Проверяем выписку по счёту (должно быть 2 операции: списание и пополнение)
        entries_resp = await client.get(f"/api/v1/ledger/accounts/{account_id}/entries")
        assert entries_resp.status_code == 200
        entries = entries_resp.json()
        assert len(entries) == 2
        assert entries[0]["entry_type"] == "charge"
        assert entries[1]["entry_type"] == "deposit"

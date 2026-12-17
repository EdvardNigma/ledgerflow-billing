from decimal import Decimal
import hashlib
import hmac
import json
import redis.asyncio as redis

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.schemas.ledger import TransactionRequest, TransactionResponse
from app.services.ledger import LedgerService

router = APIRouter(prefix="/api/v1/webhooks", tags=["Webhooks"])

class PaymentWebhookPayload(BaseModel):
    payment_id: str = Field(..., min_length=1, max_length=128)
    account_id: int = Field(..., gt=0)
    amount: Decimal = Field(..., gt=0, max_digits=18, decimal_places=2)

def verify_signature(raw_body: bytes, signature: str | None) -> None:
    if not signature:
        raise HTTPException(status_code=401, detail="Missing signature")
    expected = hmac.new(
        settings.WEBHOOK_SECRET.encode(), raw_body, hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise HTTPException(status_code=401, detail="Invalid signature")

@router.post("/payment", response_model=TransactionResponse)
async def handle_payment_webhook(
    request: Request,
    payload: PaymentWebhookPayload,
    x_signature: str | None = Header(default=None, alias="X-Signature"),
    db: AsyncSession = Depends(get_db),
):
    raw_body = await request.body()
    verify_signature(raw_body, x_signature)

    redis_client = redis.from_url(settings.redis_url)
    cache_key = f"webhook:payment:{payload.payment_id}"
    try:
        if cache_key:
            cached = await redis_client.get(cache_key)
            if cached:
                return json.loads(cached)

        deposit_req = TransactionRequest(
            account_id=payload.account_id,
            amount=payload.amount,
            description=f"External payment {payload.payment_id}",
        )
        account, entry = await LedgerService.deposit(db, deposit_req)

        result = {
            "transaction_id": str(entry.transaction_id),
            "account_id": account.id,
            "amount": str(payload.amount),
            "new_balance": str(account.balance),
            "entry_type": entry.entry_type,
        }

        if cache_key:
            await redis_client.set(cache_key, json.dumps(result), ex=86400)

        return result
    finally:
        await redis_client.aclose()



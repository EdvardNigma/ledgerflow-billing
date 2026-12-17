from decimal import Decimal
import hashlib
import hmac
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

    deposit_req = TransactionRequest(
        account_id=payload.account_id,
        amount=payload.amount,
        description=f"External payment {payload.payment_id}",
    )
    account, entry = await LedgerService.deposit(db, deposit_req)
    return TransactionResponse(
        transaction_id=entry.transaction_id,
        account_id=account.id,
        amount=entry.amount,
        new_balance=account.balance,
        entry_type=entry.entry_type,
    )

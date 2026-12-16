from fastapi import APIRouter, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.ledger import (
    AccountResponse,
    TransactionRequest,
    TransactionResponse,
    UserCreateRequest,
)
from app.services.ledger import LedgerService
from app.schemas.ledger import LedgerEntryResponse

router = APIRouter(prefix="/api/v1/ledger", tags=["Ledger"])

@router.post("/accounts", response_model=AccountResponse, status_code=201)
async def create_account(
    payload: UserCreateRequest,
    db: AsyncSession = Depends(get_db),
):
    return await LedgerService.create_user_with_account(db, payload)

@router.post("/deposit", response_model=TransactionResponse)
async def deposit_funds(
    payload: TransactionRequest,
    db: AsyncSession = Depends(get_db),
):
    account, entry = await LedgerService.deposit(db, payload)
    return TransactionResponse(
        transaction_id=entry.transaction_id,
        account_id=account.id,
        amount=entry.amount,
        new_balance=account.balance,
        entry_type=entry.entry_type,
    )

@router.post("/charge", response_model=TransactionResponse)
async def charge_funds(
    payload: TransactionRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
):
    return await LedgerService.charge(db, payload, idempotency_key)

@router.get("/accounts/{account_id}/entries", response_model=list[LedgerEntryResponse])
async def list_account_entries(
    account_id: int,
    db: AsyncSession = Depends(get_db),
):
    return await LedgerService.get_entries(db, account_id)

@router.get("/accounts/{account_id}/entries", response_model=list[LedgerEntryResponse])
async def list_account_entries(
    account_id: int,
    db: AsyncSession = Depends(get_db),
):
    return await LedgerService.get_entries(db, account_id)

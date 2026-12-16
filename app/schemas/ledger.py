from datetime import datetime
from decimal import Decimal
import uuid
from pydantic import BaseModel, ConfigDict, Field

# 1. Запрос на создание пользователя и его первого кошелька
class UserCreateRequest(BaseModel):
    email: str = Field(..., max_length=255)
    telegram_id: int | None = None
    currency: str = Field(default="RUB", max_length=10)

# 2. Запрос на пополнение или списание средств
class TransactionRequest(BaseModel):
    account_id: int = Field(..., gt=0)
    amount: Decimal = Field(..., gt=0, max_digits=18, decimal_places=2)
    description: str | None = Field(default=None, max_length=255)

# 3. Ответ с актуальным состоянием счёта
class AccountResponse(BaseModel):
    id: int
    user_id: int | None
    currency: str
    balance: Decimal
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# 4. Ответ после успешной финансовой операции
class TransactionResponse(BaseModel):
    transaction_id: uuid.UUID
    account_id: int
    amount: Decimal
    new_balance: Decimal
    entry_type: str

class LedgerEntryResponse(BaseModel):
    id: int
    transaction_id: uuid.UUID
    account_id: int
    amount: Decimal
    entry_type: str
    description: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class LedgerEntryResponse(BaseModel):
    id: int
    transaction_id: uuid.UUID
    account_id: int
    amount: Decimal
    entry_type: str
    description: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

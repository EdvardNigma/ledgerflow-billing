from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field

# 1. Запрос на оформление подписки
class SubscriptionCreateRequest(BaseModel):
    account_id: int = Field(..., gt=0)
    plan_name: str = Field(..., min_length=1, max_length=64)
    amount: Decimal = Field(..., gt=0, max_digits=18, decimal_places=2)
    interval_days: int = Field(default=30, gt=0, le=365)

# 2. Ответ с данными оформленной подписки
class SubscriptionResponse(BaseModel):
    id: int
    account_id: int
    plan_name: str
    amount: Decimal
    interval_days: int
    status: str
    next_billing_at: datetime
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

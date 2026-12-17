from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.subscription import SubscriptionCreateRequest, SubscriptionResponse
from app.services.subscription import SubscriptionService

router = APIRouter(prefix="/api/v1/subscriptions", tags=["Subscriptions"])

@router.post("", response_model=SubscriptionResponse, status_code=201)
async def create_subscription(
    payload: SubscriptionCreateRequest,
    db: AsyncSession = Depends(get_db),
):
    return await SubscriptionService.create_subscription(db, payload)

@router.post("/{subscription_id}/cancel", response_model=SubscriptionResponse)
async def cancel_subscription(
    subscription_id: int,
    db: AsyncSession = Depends(get_db),
):
    return await SubscriptionService.cancel_subscription(db, subscription_id)

@router.post("/process-due")
async def trigger_billing_cycle(
    db: AsyncSession = Depends(get_db),
):
    return await SubscriptionService.process_due_subscriptions(db)

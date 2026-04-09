from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import validate_api_key
from app.db.session import get_db_session
from app.repositories.payment_repository import PaymentRepository
from app.schemas.payment import PaymentCreateRequest, PaymentCreateResponse, PaymentDetailsResponse
from app.services.payment_service import PaymentService

router = APIRouter(prefix="/payments", tags=["payments"], dependencies=[Depends(validate_api_key)])


@router.post("", status_code=status.HTTP_202_ACCEPTED, response_model=PaymentCreateResponse)
async def create_payment(
    payload: PaymentCreateRequest,
    session: AsyncSession = Depends(get_db_session),
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
) -> PaymentCreateResponse:
    payment = await PaymentService(session).create_payment(payload, idempotency_key=idempotency_key)
    return PaymentCreateResponse(payment_id=payment.id, status=payment.status, created_at=payment.created_at)


@router.get("/{payment_id}", response_model=PaymentDetailsResponse)
async def get_payment(payment_id: UUID, session: AsyncSession = Depends(get_db_session)) -> PaymentDetailsResponse:
    payment = await PaymentRepository(session).get_by_id(payment_id)
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")
    return PaymentDetailsResponse.model_validate(payment)

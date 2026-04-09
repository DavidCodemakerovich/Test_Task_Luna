from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OutboxEvent, Payment, PaymentStatus
from app.repositories.outbox_repository import OutboxRepository
from app.repositories.payment_repository import PaymentRepository
from app.schemas.payment import PaymentCreateRequest


class PaymentService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.payment_repository = PaymentRepository(session)
        self.outbox_repository = OutboxRepository(session)

    async def create_payment(self, data: PaymentCreateRequest, idempotency_key: str) -> Payment:
        existing_payment = await self.payment_repository.get_by_idempotency_key(idempotency_key)
        if existing_payment:
            return existing_payment

        payment = Payment(
            amount=data.amount,
            currency=data.currency,
            description=data.description,
            metadata_json=data.metadata,
            status=PaymentStatus.pending,
            idempotency_key=idempotency_key,
            webhook_url=str(data.webhook_url),
        )
        await self.payment_repository.add(payment)
        await self.session.flush()

        outbox_event = OutboxEvent(
            aggregate_type="payment",
            aggregate_id=str(payment.id),
            event_type="payment.created",
            payload={"payment_id": str(payment.id)},
        )
        await self.outbox_repository.add(outbox_event)
        await self.session.commit()
        await self.session.refresh(payment)

        return payment

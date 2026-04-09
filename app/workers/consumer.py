import asyncio
from datetime import datetime, timezone

from faststream import FastStream
from faststream.rabbit import RabbitMessage, RabbitQueue

from app.db.session import SessionLocal
from app.messaging.broker import broker
from app.messaging.constants import PAYMENTS_DLQ_QUEUE, PAYMENTS_NEW_QUEUE
from app.models import PaymentStatus
from app.repositories.payment_repository import PaymentRepository
from app.services.payment_gateway import emulate_payment_gateway
from app.services.webhook_service import send_webhook_with_retry

app = FastStream(broker)


@broker.subscriber(RabbitQueue(PAYMENTS_NEW_QUEUE, durable=True))
async def handle_payment_event(body: dict, message: RabbitMessage) -> None:
    payment_id = body["payment_id"]
    attempt = int(body.get("retry_attempt", 0))

    try:
        async with SessionLocal() as session:
            repository = PaymentRepository(session)
            payment = await repository.get_by_id(payment_id)
            if payment is None:
                raise RuntimeError(f"Payment not found: {payment_id}")

            if payment.processed_at is None:
                success = await emulate_payment_gateway()
                payment.status = PaymentStatus.succeeded if success else PaymentStatus.failed
                payment.processed_at = datetime.now(timezone.utc)
                await session.flush()

            if payment.webhook_delivered_at is None:
                webhook_payload = {
                    "payment_id": str(payment.id),
                    "status": payment.status.value,
                    "processed_at": payment.processed_at.isoformat() if payment.processed_at else None,
                }
                await send_webhook_with_retry(payment.webhook_url, webhook_payload)
                payment.webhook_delivered_at = datetime.now(timezone.utc)

            await session.commit()
    except Exception as exc:  # noqa: BLE001
        if attempt >= 2:
            dlq_payload = {"payment_id": payment_id, "error": str(exc), "failed_attempts": attempt + 1}
            await broker.publish(dlq_payload, queue=PAYMENTS_DLQ_QUEUE)
            return

        retry_payload = {"payment_id": payment_id, "retry_attempt": attempt + 1}
        await asyncio.sleep(2**attempt)
        await broker.publish(retry_payload, queue=PAYMENTS_NEW_QUEUE)


if __name__ == "__main__":
    asyncio.run(app.run())

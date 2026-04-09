import asyncio
import logging

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.messaging.broker import broker
from app.messaging.constants import PAYMENTS_NEW_QUEUE
from app.repositories.outbox_repository import OutboxRepository

logger = logging.getLogger(__name__)


async def publish_outbox_once() -> None:
    async with SessionLocal() as session:
        repository = OutboxRepository(session)
        events = await repository.get_pending(limit=100)
        if not events:
            return

        for event in events:
            try:
                await broker.publish(event.payload, queue=PAYMENTS_NEW_QUEUE)
                await repository.mark_published(event)
            except Exception as exc:  # noqa: BLE001
                await repository.mark_failed(event, str(exc))
                logger.exception("Failed to publish outbox event %s", event.id)

        await session.commit()


async def outbox_publisher_loop(stop_event: asyncio.Event) -> None:
    interval = get_settings().outbox_publish_interval_seconds
    while not stop_event.is_set():
        await publish_outbox_once()
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval)
        except TimeoutError:
            continue

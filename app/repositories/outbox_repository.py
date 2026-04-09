from datetime import datetime, timedelta, timezone

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OutboxEvent, OutboxStatus


class OutboxRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def add(self, event: OutboxEvent) -> OutboxEvent:
        self.session.add(event)
        return event

    async def get_pending(self, limit: int = 50) -> list[OutboxEvent]:
        now = datetime.now(timezone.utc)
        stmt: Select = (
            select(OutboxEvent)
            .where(OutboxEvent.status == OutboxStatus.pending, OutboxEvent.next_attempt_at <= now)
            .order_by(OutboxEvent.created_at.asc())
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def mark_published(self, event: OutboxEvent) -> None:
        event.status = OutboxStatus.published
        event.published_at = datetime.now(timezone.utc)
        event.last_error = None

    async def mark_failed(self, event: OutboxEvent, error: str) -> None:
        event.attempts += 1
        event.last_error = error[:500]
        if event.attempts >= 3:
            event.status = OutboxStatus.failed
        else:
            event.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=2**event.attempts)

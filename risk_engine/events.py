"""Domain events, published through a transactional outbox.

publish() stores the event in the same transaction as the change that caused it; the relay task
(tasks.relay_events) sends committed events to the PayFlow event stream.
"""

from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from risk_engine.models import OutboxEvent, new_id, utcnow


def publish(session: Session, event_type: str, payload: Mapping[str, Any]) -> OutboxEvent:
    event = OutboxEvent(id=new_id("evt"), event_type=event_type, payload=dict(payload), created_at=utcnow())
    session.add(event)
    return event


def pending(session: Session, limit: int = 100) -> list[OutboxEvent]:
    """Unsent events, oldest first. Locked rows are skipped so that relays can run in parallel."""
    query = (
        select(OutboxEvent)
        .where(OutboxEvent.published_at.is_(None))
        .order_by(OutboxEvent.created_at)
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    return list(session.scalars(query))

"""Audit log of administrative changes, written in the same transaction as the change itself."""

from typing import Any

from sqlalchemy.orm import Session

from risk_engine.models import AuditEntry, utcnow


def record(
    session: Session,
    *,
    actor: str,
    action: str,
    target: str,
    before: dict[str, Any] | None,
    after: dict[str, Any] | None,
) -> AuditEntry:
    entry = AuditEntry(
        actor=actor, action=action, target=target, before=before, after=after, created_at=utcnow()
    )
    session.add(entry)
    return entry

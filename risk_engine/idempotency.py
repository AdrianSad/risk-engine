"""Idempotency-Key handling: the same key within 24 hours returns the stored response."""

import hashlib
from datetime import timedelta

from sqlalchemy.orm import Session

from risk_engine import settings
from risk_engine.models import IdempotencyRecord, utcnow
from risk_engine.schemas import AssessmentRequest, AssessmentResponse


def fingerprint(request: AssessmentRequest) -> str:
    """Hash of the fields that identify the payment, to detect a key reused for another payment."""
    parts = (request.payment_id, request.merchant_id, str(request.amount_minor), request.currency)
    material = "|".join(parts)
    return hashlib.sha256(material.encode()).hexdigest()


def lookup(session: Session, key: str) -> IdempotencyRecord | None:
    record = session.get(IdempotencyRecord, key)
    if record is None:
        return None
    if record.created_at < utcnow() - timedelta(hours=settings.IDEMPOTENCY_TTL_HOURS):
        session.delete(record)
        session.flush()
        return None
    return record


def store(session: Session, key: str, request: AssessmentRequest, response: AssessmentResponse) -> None:
    session.add(
        IdempotencyRecord(
            key=key,
            fingerprint=fingerprint(request),
            response_body=response.model_dump(mode="json"),
            created_at=utcnow(),
        )
    )

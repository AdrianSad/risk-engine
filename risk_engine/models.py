"""Database models (SQLAlchemy 2). All timestamps are stored in UTC."""

import enum
import secrets
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import JSON, BigInteger, DateTime, Enum, String, TypeDecorator
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(12)}"


class UtcDateTime(TypeDecorator[datetime]):
    """Timezone-aware datetime, always written and read back in UTC."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetimes are not allowed")
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class Outcome(enum.StrEnum):
    APPROVE = "approve"
    REQUIRE_SCA = "require_sca"
    DECLINE = "decline"


class Base(DeclarativeBase):
    pass


class DecisionRecord(Base):
    """One row per risk decision. Rows are only ever inserted."""

    __tablename__ = "decision_log"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    payment_id: Mapped[str] = mapped_column(String(64), index=True)
    merchant_id: Mapped[str] = mapped_column(String(64))
    amount_minor: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3))
    eur_minor: Mapped[int] = mapped_column(BigInteger)
    card_token: Mapped[str] = mapped_column(String(64), index=True)
    card_bin: Mapped[str] = mapped_column(String(8))
    card_last4: Mapped[str] = mapped_column(String(4))
    device_id: Mapped[str | None] = mapped_column(String(128), index=True)
    score: Mapped[int]
    reasons: Mapped[list[str]] = mapped_column(JSON)
    model_version: Mapped[str] = mapped_column(String(16))
    outcome: Mapped[Outcome] = mapped_column(Enum(Outcome, native_enum=False, length=16))
    exemption: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime, index=True)


class CardScaState(Base):
    """Low-value exemption counters of a card since its last Strong Customer Authentication."""

    __tablename__ = "card_sca_state"

    card_token: Mapped[str] = mapped_column(String(64), primary_key=True)
    consecutive_exemptions: Mapped[int] = mapped_column(default=0)
    exempted_since_sca_minor: Mapped[int] = mapped_column(BigInteger, default=0)
    last_sca_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class RiskThreshold(Base):
    """Analyst override of a scoring rule threshold (defaults live in settings)."""

    __tablename__ = "risk_threshold"

    name: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[int]
    updated_by: Mapped[str] = mapped_column(String(128))
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)


class ThresholdRecommendation(Base):
    __tablename__ = "threshold_recommendation"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64))
    current_value: Mapped[int]
    recommended_value: Mapped[int]
    sample_size: Mapped[int]
    computed_at: Mapped[datetime] = mapped_column(UtcDateTime, index=True)


class AuditEntry(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(128))
    action: Mapped[str] = mapped_column(String(64))
    target: Mapped[str] = mapped_column(String(128))
    before: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    after: Mapped[dict[str, Any] | None] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_key"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    response_body: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


class OutboxEvent(Base):
    __tablename__ = "event_outbox"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
    published_at: Mapped[datetime | None] = mapped_column(UtcDateTime, index=True)

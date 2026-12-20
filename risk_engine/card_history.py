"""What we already know about a card and its device when a new payment comes in."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from risk_engine.models import CardScaState, DecisionRecord, utcnow
from risk_engine.schemas import AssessmentRequest


@dataclass(frozen=True)
class CardHistory:
    attempts_last_hour: int = 0
    consecutive_exemptions: int = 0
    exempted_since_sca_minor: int = 0
    device_first_seen: datetime | None = None


def load_card_history(session: Session, request: AssessmentRequest) -> CardHistory:
    one_hour_ago = utcnow() - timedelta(hours=1)
    attempts = session.scalar(
        select(func.count())
        .select_from(DecisionRecord)
        .where(DecisionRecord.card_token == request.card.token, DecisionRecord.created_at >= one_hour_ago)
    )
    device_first_seen = None
    if request.device is not None:
        device_first_seen = session.scalar(
            select(func.min(DecisionRecord.created_at)).where(
                DecisionRecord.device_id == request.device.fingerprint
            )
        )
    state = session.get(CardScaState, request.card.token)
    return CardHistory(
        attempts_last_hour=attempts or 0,
        consecutive_exemptions=state.consecutive_exemptions if state else 0,
        exempted_since_sca_minor=state.exempted_since_sca_minor if state else 0,
        device_first_seen=device_first_seen,
    )

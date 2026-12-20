"""Decision log: every risk decision, kept for disputes, regulator questions and model monitoring."""

from sqlalchemy.orm import Session

from risk_engine.models import DecisionRecord, Outcome, new_id, utcnow
from risk_engine.schemas import AssessmentRequest
from risk_engine.scoring.scorer import ScoreResult


def write(session: Session, payment: AssessmentRequest, result: ScoreResult, outcome: Outcome,
          exemption: str | None) -> DecisionRecord:
    """Append one decision. Of the card, only the token, BIN and last four digits are kept."""
    record = DecisionRecord(
        id=new_id('dec'),
        payment_id=payment.payment_id,
        merchant_id=payment.merchant_id,
        amount_minor=payment.amount_minor,
        currency=payment.currency,
        eur_minor=payment.eur_minor,
        card_token=payment.card.token,
        card_bin=payment.card.bin,
        card_last4=payment.card.last4,
        device_id=payment.device.fingerprint if payment.device else None,
        score=result.score,
        reasons=list(result.reasons),
        model_version=result.model_version,
        outcome=outcome,
        exemption=exemption,
        created_at=utcnow(),
    )
    session.add(record)
    session.flush()
    return record

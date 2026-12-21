"""Risk assessment of one card payment: score it, decide on 3-D Secure, record the decision."""

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from typing import TypeVar

from sqlalchemy.orm import Session

from risk_engine import events, settings
from risk_engine.card_history import load_card_history
from risk_engine.decisions import log as decision_log
from risk_engine.models import CardScaState, Outcome, new_id, utcnow
from risk_engine.sca.policy import ScaPolicy, is_eea
from risk_engine.schemas import AssessmentRequest, AssessmentResponse
from risk_engine.scoring.scorer import RiskScorer
from risk_engine.scoring.thresholds import load_thresholds

logger = logging.getLogger(__name__)

T = TypeVar("T")

LOW_VALUE = "low_value"

_executor = ThreadPoolExecutor(max_workers=16, thread_name_prefix="scoring")
sca_policy = ScaPolicy()


class ScoringTimeout(Exception):
    """Scoring did not finish within SCORING_TIMEOUT_SECONDS."""


def assess(request: AssessmentRequest, session: Session) -> AssessmentResponse:
    """Assess one payment. The caller commits the session."""
    history = load_card_history(session, request)
    scorer = RiskScorer(load_thresholds(session))
    try:
        result = _run_with_timeout(lambda: scorer.score(request, history), settings.SCORING_TIMEOUT_SECONDS)
    except ScoringTimeout:
        logger.warning("scoring timed out for payment %s, falling back to 3-D Secure", request.payment_id)
        return _fallback_response(request)

    outcome, exemption = _outcome_for(result.score), None
    if outcome is Outcome.APPROVE and is_eea(request.card.issuer_country):
        if sca_policy.exempt(request, history):
            exemption = LOW_VALUE
        else:
            outcome = Outcome.REQUIRE_SCA

    record = decision_log.write(session, request, result, outcome, exemption)
    _update_sca_state(session, request, outcome, exemption)
    events.publish(
        session,
        "risk.decision.made",
        {
            "assessmentId": record.id,
            "paymentId": request.payment_id,
            "merchantId": request.merchant_id,
            "outcome": outcome.value,
            "score": result.score,
            "exemption": exemption,
            "reasons": list(result.reasons),
            "modelVersion": result.model_version,
            "occurredAt": record.created_at.isoformat(),
        },
    )
    return AssessmentResponse(
        assessment_id=record.id,
        payment_id=request.payment_id,
        outcome=outcome,
        score=result.score,
        sca_required=outcome is Outcome.REQUIRE_SCA,
        exemption=exemption,
        reasons=list(result.reasons),
        model_version=result.model_version,
    )


def _fallback_response(request: AssessmentRequest) -> AssessmentResponse:
    """3-D Secure for a payment we could not score in time."""
    return AssessmentResponse(
        assessment_id=new_id("dec"),
        payment_id=request.payment_id,
        outcome=Outcome.REQUIRE_SCA,
        score=settings.CHALLENGE_SCORE,
        sca_required=True,
        exemption=None,
        reasons=["scoring_timeout"],
        model_version=settings.MODEL_VERSION,
    )


def _outcome_for(score: int) -> Outcome:
    if score >= settings.DECLINE_SCORE:
        return Outcome.DECLINE
    if score >= settings.CHALLENGE_SCORE:
        return Outcome.REQUIRE_SCA
    return Outcome.APPROVE


def _update_sca_state(
    session: Session, request: AssessmentRequest, outcome: Outcome, exemption: str | None
) -> None:
    token = request.card.token
    state = session.get(CardScaState, token)
    if state is None:
        state = CardScaState(card_token=token, consecutive_exemptions=0, exempted_since_sca_minor=0)
        session.add(state)
    if exemption == LOW_VALUE:
        state.consecutive_exemptions += 1
        state.exempted_since_sca_minor += request.eur_minor
    elif outcome is Outcome.REQUIRE_SCA:
        state.consecutive_exemptions = 0
        state.exempted_since_sca_minor = 0
        state.last_sca_at = utcnow()


def _run_with_timeout(fn: Callable[[], T], seconds: float) -> T:
    future = _executor.submit(fn)
    try:
        return future.result(timeout=seconds)
    except FutureTimeout:
        future.cancel()
        raise ScoringTimeout from None

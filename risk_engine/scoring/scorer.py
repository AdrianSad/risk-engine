"""Turns the results of the scoring rules into one risk score from 0 to 100."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING

from risk_engine import settings
from risk_engine.scoring import rules

if TYPE_CHECKING:
    from risk_engine.card_history import CardHistory
    from risk_engine.schemas import AssessmentRequest

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ScoreResult:
    score: int
    reasons: tuple[str, ...]
    model_version: str = settings.MODEL_VERSION


class RiskScorer:
    """Scores payments against one set of rule thresholds. Create one per request."""

    def __init__(self, thresholds: Mapping[str, int]) -> None:
        missing = settings.DEFAULT_THRESHOLDS.keys() - thresholds.keys()
        if missing:
            raise ValueError(f"missing thresholds: {sorted(missing)}")
        self._thresholds = thresholds

    def score(self, payment: AssessmentRequest, history: CardHistory) -> ScoreResult:
        def log_line(result: ScoreResult) -> str:
            """One-line summary of the result for the scoring log."""
            reasons = ",".join(result.reasons) or "-"
            return (
                f"payment={payment.payment_id} merchant={payment.merchant_id} card={payment.card.masked} "
                f"score={result.score} reasons={reasons}"
            )

        signals = [
            rules.velocity(history, self._thresholds),
            rules.amount(payment, self._thresholds),
            rules.bin_country_mismatch(payment),
            rules.device(payment, history, self._thresholds),
        ]
        fired = [signal for signal in signals if signal is not None]
        result = ScoreResult(
            score=min(settings.MAX_SCORE, sum(signal.points for signal in fired)),
            reasons=tuple(signal.reason for signal in fired),
        )
        logger.info("scored %s", log_line(result))
        return result

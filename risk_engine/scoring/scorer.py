"""Combines the scoring rules into one risk score between 0 and 100."""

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
    """Scores payments with a fixed set of rule thresholds (one scorer per request)."""

    def __init__(self, thresholds: Mapping[str, int]) -> None:
        missing = settings.DEFAULT_THRESHOLDS.keys() - thresholds.keys()
        if missing:
            raise ValueError(f'missing thresholds: {sorted(missing)}')
        self._thresholds = thresholds

    def score(self, payment: AssessmentRequest, history: CardHistory) -> ScoreResult:
        def log_scored(result: ScoreResult) -> None:
            """Log the score together with the input it was computed from."""
            logger.info('scored payment=%s score=%s reasons=%s input=%s', payment.payment_id, result.score,
                        ','.join(result.reasons) or '-', payment.model_dump(mode='json'))

        fired = self._fired_signals(payment, history)
        result = ScoreResult(score=self._total(fired), reasons=tuple(signal.reason for signal in fired))
        log_scored(result)
        return result

    def _fired_signals(self, payment: AssessmentRequest, history: CardHistory) -> list[rules.Signal]:
        signals = [
            rules.velocity(history, self._thresholds),
            rules.amount(payment, self._thresholds),
            rules.bin_country_mismatch(payment),
            rules.device(payment, history, self._thresholds),
        ]
        return [signal for signal in signals if signal is not None]

    @staticmethod
    def _total(fired: list[rules.Signal]) -> int:
        return min(settings.MAX_SCORE, sum(signal.points for signal in fired))

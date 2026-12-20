"""Strong Customer Authentication (3-D Secure) exemptions."""

from __future__ import annotations

from typing import TYPE_CHECKING

from risk_engine import settings

if TYPE_CHECKING:
    from risk_engine.card_history import CardHistory
    from risk_engine.schemas import AssessmentRequest


def is_eea(country: str) -> bool:
    return country.upper() in settings.EEA_COUNTRIES


class ScaPolicy:
    """Low-value exemption for cards issued in the EEA.

    A payment may skip 3-D Secure when its EUR amount is below the low-value limit, the card has had at most
    the maximum number of exempted payments in a row before it, and the exempted total since the card's last
    authentication, this payment included, stays within the cumulative limit.
    """

    def __init__(self, limit_minor: int = settings.LOW_VALUE_LIMIT_MINOR,
                 max_consecutive: int = settings.LOW_VALUE_MAX_CONSECUTIVE,
                 cumulative_limit_minor: int = settings.LOW_VALUE_CUMULATIVE_LIMIT_MINOR) -> None:
        self.limit_minor = limit_minor
        self.max_consecutive = max_consecutive
        self.cumulative_limit_minor = cumulative_limit_minor

    def exempt(self, payment: AssessmentRequest, history: CardHistory) -> bool:
        if payment.eur_minor >= self.limit_minor:
            return False
        if history.consecutive_exemptions > self.max_consecutive:
            return False
        return history.exempted_since_sca_minor + payment.eur_minor <= self.cumulative_limit_minor

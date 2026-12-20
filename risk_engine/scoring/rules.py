"""Scoring rules.

A rule checks one aspect of a payment. When it fires it returns a Signal with a
reason code and a number of points; otherwise it returns None. RiskScorer sums up
the points of all signals.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from risk_engine.card_history import CardHistory
    from risk_engine.schemas import AssessmentRequest


@dataclass(frozen=True)
class Signal:
    reason: str
    points: int


def velocity(history: CardHistory, thresholds: Mapping[str, int]) -> Signal | None:
    """The same card was tried many times within the last hour."""
    limit = thresholds["velocity_per_hour"]
    if history.attempts_last_hour >= limit * 2:
        return Signal("velocity_very_high", 45)
    if history.attempts_last_hour >= limit:
        return Signal("velocity_high", 25)
    return None


def amount(payment: AssessmentRequest, thresholds: Mapping[str, int]) -> Signal | None:
    """A large payment, compared in EUR so that one threshold fits all currencies."""
    high = thresholds["high_amount_eur_minor"]
    if payment.eur_minor >= high * 4:
        return Signal("amount_very_high", 35)
    if payment.eur_minor >= high:
        return Signal("amount_high", 15)
    return None


def bin_country_mismatch(payment: AssessmentRequest) -> Signal | None:
    """Card issuing country (from the BIN) differs from the customer's IP country."""
    ip_country = payment.customer.ip_country
    if ip_country is None or ip_country == payment.card.issuer_country:
        return None
    return Signal("bin_country_mismatch", 20)


def device(
    payment: AssessmentRequest, history: CardHistory, thresholds: Mapping[str, int]
) -> Signal | None:
    """The payment has no device fingerprint, or the device is new to us."""
    if payment.device is None:
        return Signal("device_missing", 10)
    first_seen = history.device_first_seen
    new_device_age = timedelta(days=thresholds["new_device_days"])
    if first_seen is None or datetime.now(timezone.utc) - first_seen < new_device_age:
        return Signal("device_new", 15)
    return None

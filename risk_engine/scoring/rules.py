"""Scoring rules.

Each rule looks at one aspect of a payment and returns a Signal (reason code and points) when it fires, or
None when it has nothing to say. RiskScorer adds up the points.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from risk_engine.card_history import CardHistory
    from risk_engine.schemas import AssessmentRequest

# Gambling, quasi-cash (incl. crypto), money transfer, securities brokers and inbound telemarketing.
HIGH_RISK_MCC = frozenset({'4829', '5967', '6051', '6211', '7995'})


@dataclass(frozen=True)
class Signal:
    reason: str
    points: int


def velocity(history: CardHistory, thresholds: Mapping[str, int]) -> Signal | None:
    """Many attempts with the same card within the last hour."""
    limit = thresholds['velocity_per_hour']
    if history.attempts_last_hour >= limit * 2:
        return Signal('velocity_very_high', 45)
    if history.attempts_last_hour >= limit:
        return Signal('velocity_high', 25)
    return None


def amount(payment: AssessmentRequest, thresholds: Mapping[str, int]) -> Signal | None:
    """Large payment. Compared in EUR, so one threshold works for every currency."""
    high = thresholds['high_amount_eur_minor']
    if payment.eur_minor >= high * 4:
        return Signal('amount_very_high', 35)
    if payment.eur_minor >= high:
        return Signal('amount_high', 15)
    return None


def bin_country_mismatch(payment: AssessmentRequest) -> Signal | None:
    """Card issued in one country (from the BIN) while the customer connects from another."""
    ip_country = payment.customer.ip_country
    if ip_country is None or ip_country == payment.card.issuer_country:
        return None
    return Signal('bin_country_mismatch', 20)


def device(payment: AssessmentRequest, history: CardHistory, thresholds: Mapping[str, int]) -> Signal | None:
    """No device fingerprint, or a device we first saw only recently."""
    if payment.device is None:
        return Signal('device_missing', 10)
    first_seen = history.device_first_seen
    new_device_age = timedelta(days=thresholds['new_device_days'])
    if first_seen is None or datetime.now(timezone.utc) - first_seen < new_device_age:
        return Signal('device_new', 15)
    return None


def merchant_category(payment: AssessmentRequest) -> Signal | None:
    """Merchant category with a high fraud and chargeback rate."""
    if payment.merchant_category_code in HIGH_RISK_MCC:
        return Signal('merchant_category_high_risk', 15)
    return None

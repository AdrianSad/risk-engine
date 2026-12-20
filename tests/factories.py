"""Builders for test payments and card histories."""

from datetime import datetime, timedelta, timezone
from typing import Any

from risk_engine.card_history import CardHistory
from risk_engine.schemas import AssessmentRequest

PAN = "4111111111111111"


def payment_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "payment_id": "pay_7Hc2Qm",
        "merchant_id": "mer_nordic_outdoor",
        "amount_minor": 1_500,
        "currency": "EUR",
        "eur_minor": 1_500,
        "card": {
            "number": PAN,
            "expiry_month": 9,
            "expiry_year": 2029,
            "token": "tok_8f2b6c1d9e",
            "issuer_country": "SE",
            "holder_name": "Elin Berg",
        },
        "customer": {"email": "elin.berg@example.com", "ip_address": "81.2.69.160", "ip_country": "SE"},
        "device": {"fingerprint": "dev_4c1f9a7e"},
    }
    payload.update(overrides)
    return payload


def payment(**overrides: Any) -> AssessmentRequest:
    return AssessmentRequest.model_validate(payment_payload(**overrides))


def card(**overrides: Any) -> dict[str, Any]:
    return {**payment_payload()["card"], **overrides}


def history(**overrides: Any) -> CardHistory:
    """History of a card used before from a device we have known for a month."""
    values: dict[str, Any] = {"device_first_seen": datetime.now(timezone.utc) - timedelta(days=30)}
    values.update(overrides)
    return CardHistory(**values)

import pytest

from risk_engine import settings
from risk_engine.scoring.scorer import RiskScorer
from tests.factories import history, payment

THRESHOLDS = dict(settings.DEFAULT_THRESHOLDS)


def score(request=None, card_history=None, thresholds=THRESHOLDS):
    return RiskScorer(thresholds).score(request or payment(), card_history or history())


def test_ordinary_payment_scores_zero():
    result = score()

    assert result.score == 0
    assert result.reasons == ()
    assert result.model_version == settings.MODEL_VERSION


def test_velocity_and_large_amount_add_up():
    result = score(payment(amount_minor=250_000, eur_minor=250_000), history(attempts_last_hour=12))

    assert result.score == 80
    assert result.reasons == ("velocity_very_high", "amount_very_high")


def test_card_country_differs_from_ip_country():
    result = score(payment(customer={"ip_country": "NG"}))

    assert result.reasons == ("bin_country_mismatch",)
    assert result.score == 20


def test_new_and_missing_devices():
    assert score(card_history=history(device_first_seen=None)).reasons == ("device_new",)
    assert score(payment(device=None)).reasons == ("device_missing",)


def test_high_risk_merchant_category():
    assert score(payment(merchant_category_code="7995")).reasons == ("merchant_category_high_risk",)
    assert score(payment(merchant_category_code="5411")).reasons == ()
    assert score(payment(merchant_category_code=None)).reasons == ()


def test_score_is_capped_at_100():
    request = payment(amount_minor=900_000, eur_minor=900_000, device=None, customer={"ip_country": "BR"})

    assert score(request, history(attempts_last_hour=20)).score == settings.MAX_SCORE


def test_uses_given_thresholds():
    thresholds = {**THRESHOLDS, "velocity_per_hour": 3}

    result = score(card_history=history(attempts_last_hour=3), thresholds=thresholds)

    assert result.reasons == ("velocity_high",)


def test_rejects_incomplete_thresholds():
    with pytest.raises(ValueError, match="velocity_per_hour"):
        RiskScorer({"high_amount_eur_minor": 50_000, "new_device_days": 2})

import time

from sqlalchemy import select

from risk_engine import settings
from risk_engine.models import CardScaState, DecisionRecord, OutboxEvent
from risk_engine.scoring.scorer import RiskScorer, ScoreResult
from tests.factories import PAN, card, payment_payload

HEADERS = {"Idempotency-Key": "idem-5b0e7d21"}


def fixed_score(monkeypatch, value: int, *reasons: str) -> None:
    monkeypatch.setattr(RiskScorer, "score", lambda self, payment, history: ScoreResult(value, reasons))


def test_idempotency_key_is_required(client):
    response = client.post("/assessments", json=payment_payload())

    assert response.status_code == 400


def test_small_eea_payment_gets_low_value_exemption(client, session):
    response = client.post("/assessments", json=payment_payload(), headers=HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "approve"
    assert body["exemption"] == "low_value"
    assert body["sca_required"] is False
    state = session.get(CardScaState, "tok_8f2b6c1d9e")
    assert (state.consecutive_exemptions, state.exempted_since_sca_minor) == (1, 1_500)


def test_decision_is_logged_without_card_number(client, session):
    body = client.post("/assessments", json=payment_payload(), headers=HEADERS).json()

    record = session.scalars(select(DecisionRecord)).one()
    assert record.id == body["assessment_id"]
    assert (record.score, record.reasons) == (body["score"], body["reasons"])
    assert record.model_version == body["model_version"] == settings.MODEL_VERSION
    assert (record.card_token, record.card_bin, record.card_last4) == ("tok_8f2b6c1d9e", "411111", "1111")
    assert PAN not in repr(vars(record))


def test_decision_event_is_published(client, session):
    body = client.post("/assessments", json=payment_payload(), headers=HEADERS).json()

    event = session.scalars(select(OutboxEvent)).one()
    assert event.event_type == "risk.decision.made"
    assert event.payload["assessmentId"] == body["assessment_id"]
    assert event.published_at is None


def test_same_key_replays_the_first_response(client, session):
    first = client.post("/assessments", json=payment_payload(), headers=HEADERS)
    second = client.post("/assessments", json=payment_payload(), headers=HEADERS)

    assert second.status_code == 200
    assert second.json() == first.json()
    assert second.headers["Idempotent-Replayed"] == "true"
    assert len(session.scalars(select(DecisionRecord)).all()) == 1


def test_same_key_for_another_payment_is_rejected(client):
    client.post("/assessments", json=payment_payload(), headers=HEADERS)

    response = client.post("/assessments", json=payment_payload(payment_id="pay_9Xr4Lw"), headers=HEADERS)

    assert response.status_code == 422


def test_high_score_declines(client, monkeypatch):
    fixed_score(monkeypatch, settings.DECLINE_SCORE, "velocity_very_high", "amount_very_high")

    body = client.post("/assessments", json=payment_payload(), headers=HEADERS).json()

    assert body["outcome"] == "decline"
    assert body["sca_required"] is False


def test_challenge_band_requires_3ds_even_for_small_payments(client, monkeypatch):
    fixed_score(monkeypatch, settings.CHALLENGE_SCORE, "velocity_high", "bin_country_mismatch")

    body = client.post("/assessments", json=payment_payload(), headers=HEADERS).json()

    assert body["outcome"] == "require_sca"
    assert body["exemption"] is None


def test_low_risk_card_from_outside_the_eea_skips_3ds(client):
    payload = payment_payload(
        card=card(issuer_country="US"), customer={"ip_country": "US"}, amount_minor=45_000, eur_minor=45_000
    )

    body = client.post("/assessments", json=payload, headers=HEADERS).json()

    assert body["outcome"] == "approve"
    assert body["exemption"] is None


def test_scoring_timeout_falls_back_to_3ds(client, monkeypatch):
    def slow_score(self, payment, history):
        time.sleep(0.2)
        return ScoreResult(0, ())

    monkeypatch.setattr(RiskScorer, "score", slow_score)
    monkeypatch.setattr(settings, "SCORING_TIMEOUT_SECONDS", 0.01)

    body = client.post("/assessments", json=payment_payload(), headers=HEADERS).json()

    assert body["outcome"] == "require_sca"
    assert body["reasons"] == ["scoring_timeout"]

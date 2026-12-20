import pytest

from risk_engine.card_history import CardHistory
from risk_engine.sca.policy import ScaPolicy, is_eea
from tests.factories import payment

policy = ScaPolicy()


def small_payment(eur_minor: int = 1_500):
    return payment(amount_minor=eur_minor, eur_minor=eur_minor)


@pytest.mark.parametrize(
    ("eur_minor", "exempt"), [(500, True), (2_999, True), (3_000, False), (12_000, False)]
)
def test_amount_must_be_below_30_eur(eur_minor, exempt):
    assert policy.exempt(small_payment(eur_minor), CardHistory()) is exempt


def test_sixth_exemption_in_a_row_is_allowed():
    assert policy.exempt(small_payment(), CardHistory(consecutive_exemptions=5))


def test_seventh_exemption_in_a_row_needs_sca():
    assert not policy.exempt(small_payment(), CardHistory(consecutive_exemptions=6))


def test_cumulative_exempted_amount_may_reach_100_eur():
    assert policy.exempt(small_payment(1_500), CardHistory(exempted_since_sca_minor=8_500))


def test_cumulative_exempted_amount_above_100_eur_needs_sca():
    assert not policy.exempt(small_payment(1_500), CardHistory(exempted_since_sca_minor=9_000))


@pytest.mark.parametrize(
    ("country", "eea"), [("SE", True), ("no", True), ("IS", True), ("GB", False), ("US", False)]
)
def test_eea_countries(country, eea):
    assert is_eea(country) is eea

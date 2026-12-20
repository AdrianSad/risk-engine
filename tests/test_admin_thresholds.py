from sqlalchemy import select

from risk_engine.models import AuditEntry, RiskThreshold

ANALYST = {"X-Auth-User": "maria.k", "X-Auth-Roles": "viewer, risk-analyst"}
VIEWER = {"X-Auth-User": "tomas.b", "X-Auth-Roles": "viewer"}


def test_analyst_changes_a_threshold_and_the_change_is_audited(client, session):
    response = client.put("/admin/thresholds/velocity_per_hour", json={"value": 8}, headers=ANALYST)

    assert response.status_code == 200
    assert response.json()["value"] == 8
    assert response.json()["updated_by"] == "maria.k"
    entry = session.scalars(select(AuditEntry)).one()
    assert (entry.actor, entry.action, entry.target) == ("maria.k", "threshold.updated", "velocity_per_hour")
    assert (entry.before, entry.after) == ({"value": 5}, {"value": 8})


def test_other_roles_cannot_change_thresholds(client, session):
    response = client.put("/admin/thresholds/velocity_per_hour", json={"value": 50}, headers=VIEWER)

    assert response.status_code == 403
    assert session.scalars(select(RiskThreshold)).all() == []
    assert session.scalars(select(AuditEntry)).all() == []


def test_anonymous_calls_are_rejected(client):
    assert client.put("/admin/thresholds/velocity_per_hour", json={"value": 8}).status_code == 401
    assert client.get("/admin/thresholds").status_code == 401


def test_unknown_threshold(client):
    response = client.put("/admin/thresholds/decline_score", json={"value": 90}, headers=ANALYST)

    assert response.status_code == 404


def test_value_must_be_positive(client):
    response = client.put("/admin/thresholds/new_device_days", json={"value": 0}, headers=ANALYST)

    assert response.status_code == 422


def test_bulk_update_applies_all_values(client):
    values = {"velocity_per_hour": 7, "new_device_days": 3}

    response = client.put("/admin/thresholds/bulk", json={"values": values}, headers=ANALYST)

    assert response.status_code == 200
    assert {item["name"]: item["value"] for item in response.json()} == values
    assert {item["updated_by"] for item in response.json()} == {"maria.k"}


def test_bulk_update_rejects_unknown_names(client, session):
    values = {"velocity_per_hour": 7, "decline_score": 90}

    response = client.put("/admin/thresholds/bulk", json={"values": values}, headers=ANALYST)

    assert response.status_code == 404
    assert session.scalars(select(RiskThreshold)).all() == []


def test_list_shows_defaults_and_overrides(client):
    client.put("/admin/thresholds/high_amount_eur_minor", json={"value": 80_000}, headers=ANALYST)

    listed = {item["name"]: item for item in client.get("/admin/thresholds", headers=VIEWER).json()}

    assert listed["high_amount_eur_minor"]["value"] == 80_000
    assert listed["velocity_per_hour"] == {
        "name": "velocity_per_hour",
        "value": 5,
        "updated_by": None,
        "updated_at": None,
    }

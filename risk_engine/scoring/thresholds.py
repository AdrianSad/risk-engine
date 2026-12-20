"""Current scoring rule thresholds: analyst overrides on top of the defaults in settings."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from risk_engine import settings
from risk_engine.models import RiskThreshold


def load_thresholds(session: Session) -> dict[str, int]:
    thresholds = dict(settings.DEFAULT_THRESHOLDS)
    for row in session.scalars(select(RiskThreshold)):
        if row.name in thresholds:
            thresholds[row.name] = row.value
    return thresholds

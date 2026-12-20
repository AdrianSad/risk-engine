"""Admin API for scoring rule thresholds, used by the risk console."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from risk_engine import audit, settings
from risk_engine.auth import Principal, current_principal, requires_role
from risk_engine.db import get_session
from risk_engine.models import RiskThreshold, ThresholdRecommendation, utcnow
from risk_engine.schemas import BulkThresholdUpdate, RecommendationView, ThresholdUpdate, ThresholdView

router = APIRouter(tags=["admin"])

CurrentPrincipal = Annotated[Principal, Depends(current_principal)]
DbSession = Annotated[Session, Depends(get_session)]


@router.get(
    "/admin/thresholds",
    response_model=list[ThresholdView],
    dependencies=[Depends(current_principal)],
)
def list_thresholds(session: DbSession) -> list[ThresholdView]:
    views = []
    for name, default in settings.DEFAULT_THRESHOLDS.items():
        row = session.get(RiskThreshold, name)
        views.append(ThresholdView.model_validate(row) if row else ThresholdView(name=name, value=default))
    return views


@router.get(
    "/admin/thresholds/recommendations",
    response_model=list[RecommendationView],
    dependencies=[Depends(current_principal)],
)
def list_recommendations(session: DbSession) -> list[ThresholdRecommendation]:
    """Recommendations from the nightly recalibration, newest first."""
    query = select(ThresholdRecommendation).order_by(ThresholdRecommendation.computed_at.desc()).limit(50)
    return list(session.scalars(query))


@router.put("/admin/thresholds/bulk", response_model=list[ThresholdView])
def update_thresholds_bulk(
    body: BulkThresholdUpdate, principal: CurrentPrincipal, session: DbSession
) -> list[ThresholdView]:
    unknown = sorted(body.values.keys() - settings.DEFAULT_THRESHOLDS.keys())
    if unknown:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"unknown thresholds {unknown}")

    rows = []
    for name, value in body.values.items():
        row = session.get(RiskThreshold, name)
        if row is None:
            row = RiskThreshold(name=name)
            session.add(row)
        row.value = value
        row.updated_by = principal.user
        row.updated_at = utcnow()
        rows.append(row)

    session.commit()
    return [ThresholdView.model_validate(row) for row in rows]


@router.put("/admin/thresholds/{name}", response_model=ThresholdView)
@requires_role("risk-analyst")
def update_threshold(
    name: str, body: ThresholdUpdate, principal: CurrentPrincipal, session: DbSession
) -> ThresholdView:
    if name not in settings.DEFAULT_THRESHOLDS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"unknown threshold {name!r}")

    row = session.get(RiskThreshold, name)
    before = row.value if row else settings.DEFAULT_THRESHOLDS[name]
    if row is None:
        row = RiskThreshold(name=name)
        session.add(row)
    row.value = body.value
    row.updated_by = principal.user
    row.updated_at = utcnow()

    audit.record(
        session,
        actor=principal.user,
        action="threshold.updated",
        target=name,
        before={"value": before},
        after={"value": body.value},
    )
    session.commit()
    return ThresholdView.model_validate(row)

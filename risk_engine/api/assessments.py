"""POST /assessments, called by the payment gateway before every card authorisation."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from risk_engine import idempotency
from risk_engine.db import get_session
from risk_engine.models import IdempotencyRecord
from risk_engine.schemas import AssessmentRequest, AssessmentResponse
from risk_engine.service import assess

router = APIRouter(tags=["assessments"])


@router.post("/assessments", response_model=AssessmentResponse)
def create_assessment(
    body: AssessmentRequest,
    response: Response,
    session: Annotated[Session, Depends(get_session)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", max_length=128)] = None,
) -> AssessmentResponse:
    if not idempotency_key:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Idempotency-Key header is required")

    stored = idempotency.lookup(session, idempotency_key)
    if stored is not None:
        return _replay(stored, body, response)

    result = assess(body, session)
    idempotency.store(session, idempotency_key, body, result)
    try:
        session.commit()
    except IntegrityError:
        # A concurrent request with the same key committed first; answer with its response.
        session.rollback()
        stored = idempotency.lookup(session, idempotency_key)
        if stored is None:
            raise
        return _replay(stored, body, response)
    return result


def _replay(stored: IdempotencyRecord, body: AssessmentRequest, response: Response) -> AssessmentResponse:
    if stored.fingerprint != idempotency.fingerprint(body):
        raise HTTPException(422, "Idempotency-Key was already used for another payment")
    response.headers["Idempotent-Replayed"] = "true"
    return AssessmentResponse.model_validate(stored.response_body)

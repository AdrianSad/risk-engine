"""Background jobs (Celery): nightly threshold recalibration and the event outbox relay."""

import asyncio
import json
import logging
from datetime import datetime, timedelta

import redis
from celery import Celery
from celery.schedules import crontab
from sqlalchemy import Select, func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from risk_engine import events, settings
from risk_engine.db import AsyncSessionLocal, SessionLocal
from risk_engine.models import DecisionRecord, Outcome, ThresholdRecommendation, utcnow
from risk_engine.scoring.thresholds import load_thresholds

logger = logging.getLogger(__name__)

celery_app = Celery("risk_engine", broker=settings.BROKER_URL)
celery_app.conf.update(timezone="UTC", task_acks_late=True, worker_prefetch_multiplier=1)
celery_app.conf.beat_schedule = {
    "recalibrate-thresholds-nightly": {
        "task": "risk_engine.tasks.recalibrate_thresholds",
        "schedule": crontab(hour=2, minute=30),
    },
    "relay-events": {
        "task": "risk_engine.tasks.relay_events",
        "schedule": 10.0,
    },
}


@celery_app.task
def recalibrate_thresholds() -> dict[str, int]:
    """Recommend rule thresholds from the decisions of the last 30 days.

    The result is stored as recommendations for the risk team to review in the console. This job does not
    change the thresholds that scoring uses.
    """
    return asyncio.run(_recalibrate_thresholds())


@celery_app.task
def relay_events() -> int:
    """Send committed outbox events to the event stream. Delivery is at least once."""
    client = redis.Redis.from_url(settings.BROKER_URL)
    with SessionLocal() as session:
        batch = events.pending(session)
        for event in batch:
            fields = {"id": event.id, "type": event.event_type, "payload": json.dumps(event.payload)}
            client.xadd(settings.EVENT_STREAM, fields)
            event.published_at = utcnow()
        session.commit()
    return len(batch)


@retry(
    retry=retry_if_exception_type(OperationalError),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=5, max=60),
    reraise=True,
)
async def _recalibrate_thresholds() -> dict[str, int]:
    since = utcnow() - timedelta(days=settings.RECALIBRATION_WINDOW_DAYS)
    async with AsyncSessionLocal() as session:
        current = await session.run_sync(load_thresholds)
        amount_p95, sample_size = (await session.execute(_amount_p95(since))).one()
        if sample_size < settings.RECALIBRATION_MIN_SAMPLE:
            logger.info("recalibration skipped: only %d decisions since %s", sample_size, since.date())
            return {}
        velocity_p99 = (await session.execute(_hourly_attempts_p99(since))).scalar_one()
        recommended = {
            "high_amount_eur_minor": round(amount_p95),
            "velocity_per_hour": max(1, round(velocity_p99)),
        }
        await session.run_sync(_store_recommendations, current, recommended, sample_size)
        await session.commit()
    logger.info("recalibration recommends %s (from %d decisions)", recommended, sample_size)
    return recommended


def _amount_p95(since: datetime) -> Select[tuple[float | None, int]]:
    return select(
        func.percentile_cont(0.95).within_group(DecisionRecord.eur_minor),
        func.count(),
    ).where(DecisionRecord.created_at >= since, DecisionRecord.outcome != Outcome.DECLINE)


def _hourly_attempts_p99(since: datetime) -> Select[tuple[float]]:
    per_card_hour = (
        select(func.count().label("attempts"))
        .where(DecisionRecord.created_at >= since)
        .group_by(DecisionRecord.card_token, func.date_trunc("hour", DecisionRecord.created_at))
        .subquery()
    )
    return select(func.percentile_cont(0.99).within_group(per_card_hour.c.attempts))


def _store_recommendations(
    session: Session, current: dict[str, int], recommended: dict[str, int], sample_size: int
) -> None:
    computed_at = utcnow()
    for name, value in recommended.items():
        session.add(
            ThresholdRecommendation(
                name=name,
                current_value=current[name],
                recommended_value=value,
                sample_size=sample_size,
                computed_at=computed_at,
            )
        )

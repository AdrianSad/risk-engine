# risk-engine

PayFlow's fraud risk service. The [payment gateway](https://github.com/AdrianSad/payment-gateway) asks it about
every card payment before authorisation. The risk engine scores the payment from 0 to 100, decides whether
Strong Customer Authentication (3-D Secure) is needed or a low-value exemption applies, and keeps a decision log
for disputes, regulators and model monitoring.

## API

| Method | Path | Notes |
|---|---|---|
| POST | `/assessments` | called by the gateway; needs `Idempotency-Key` |
| GET | `/admin/thresholds` | risk console, behind the SSO proxy |
| GET | `/admin/thresholds/recommendations` | nightly recommendations |
| PUT | `/admin/thresholds/{name}` | risk analysts only |
| GET | `/health` | |

Every decision is published as a `risk.decision.made` event on the PayFlow event stream.

## Background jobs

Celery worker and beat: nightly threshold recommendations (02:30 UTC) and the event outbox relay (every 10 s).

## Run locally

```bash
docker run -d --name risk-db -e POSTGRES_USER=risk -e POSTGRES_PASSWORD=risk -e POSTGRES_DB=risk -p 5432:5432 postgres:17
docker run -d --name risk-redis -p 6379:6379 redis:7
pip install -e ".[dev]"
python -m risk_engine.db          # creates the tables
uvicorn risk_engine.main:app --port 8082
celery -A risk_engine.tasks worker --beat -l info
pytest
```

Business rules live in Confluence (PayFlow Engineering space).

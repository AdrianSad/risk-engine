"""Risk engine settings.

Policy values are module constants, so every change to them goes through code review. Connection settings and
timeouts come from the environment.
"""

import os

SERVICE_NAME = "risk-engine"
MODEL_VERSION = "2026.11"

# Risk score bands (0-100).
DECLINE_SCORE = 85
CHALLENGE_SCORE = 60
MAX_SCORE = 100

# Low-value exemption from Strong Customer Authentication. Amounts are EUR minor units.
LOW_VALUE_LIMIT_MINOR = 3_000
LOW_VALUE_MAX_CONSECUTIVE = 5
LOW_VALUE_CUMULATIVE_LIMIT_MINOR = 10_000

# Countries of the European Economic Area (card issuer country, ISO 3166-1 alpha-2).
EEA_COUNTRIES = frozenset(
    {
        "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IS", "IE",
        "IT", "LV", "LI", "LT", "LU", "MT", "NL", "NO", "PL", "PT", "RO", "SK", "SI", "ES", "SE",
    }
)

# Scoring rule thresholds. Risk analysts can override them through the admin API; these are the defaults.
DEFAULT_THRESHOLDS: dict[str, int] = {
    "velocity_per_hour": 5,
    "high_amount_eur_minor": 50_000,
    "new_device_days": 2,
}

SCORING_TIMEOUT_SECONDS = float(os.environ.get("RISK_SCORING_TIMEOUT_SECONDS", "0.8"))
IDEMPOTENCY_TTL_HOURS = 24

RECALIBRATION_WINDOW_DAYS = 30
RECALIBRATION_MIN_SAMPLE = 1_000

DATABASE_URL = os.environ.get("RISK_DATABASE_URL", "postgresql+psycopg://risk:risk@localhost:5432/risk")
BROKER_URL = os.environ.get("RISK_BROKER_URL", "redis://localhost:6379/0")
EVENT_STREAM = os.environ.get("RISK_EVENT_STREAM", "payflow.events")

"""Request and response bodies of the HTTP API."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, StringConstraints

from risk_engine.models import Outcome

Currency = Literal["EUR", "SEK", "NOK", "DKK", "PLN", "GBP"]
CountryCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]


class Card(BaseModel):
    number: str = Field(pattern=r"^\d{12,19}$")
    expiry_month: int = Field(ge=1, le=12)
    expiry_year: int = Field(ge=2000, le=2100)
    token: str = Field(min_length=8, max_length=64)
    issuer_country: CountryCode
    holder_name: str | None = None

    @property
    def bin(self) -> str:
        return self.number[:6]

    @property
    def last4(self) -> str:
        return self.number[-4:]

    @property
    def masked(self) -> str:
        return f"{self.bin}******{self.last4}"


class Customer(BaseModel):
    email: str | None = None
    ip_address: str | None = None
    ip_country: CountryCode | None = None
    nationality: CountryCode | None = None


class Device(BaseModel):
    fingerprint: str = Field(min_length=8, max_length=128)
    user_agent: str | None = None


class AssessmentRequest(BaseModel):
    """Sent by the payment gateway before it authorises a card payment."""

    model_config = ConfigDict(extra="forbid")

    payment_id: str = Field(min_length=1, max_length=64)
    merchant_id: str = Field(min_length=1, max_length=64)
    amount_minor: PositiveInt
    currency: Currency
    eur_minor: PositiveInt = Field(description="EUR minor units at the gateway's daily reference rate")
    card: Card
    customer: Customer = Field(default_factory=Customer)
    device: Device | None = None


class AssessmentResponse(BaseModel):
    assessment_id: str
    payment_id: str
    outcome: Outcome
    score: int
    sca_required: bool
    exemption: str | None = None
    reasons: list[str]
    model_version: str


class ThresholdUpdate(BaseModel):
    value: PositiveInt


class BulkThresholdUpdate(BaseModel):
    values: dict[str, PositiveInt] = Field(min_length=1)


class ThresholdView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    value: int
    updated_by: str | None = None
    updated_at: datetime | None = None


class RecommendationView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    current_value: int
    recommended_value: int
    sample_size: int
    computed_at: datetime

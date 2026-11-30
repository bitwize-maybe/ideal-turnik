from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import IntEnum


class InputError(ValueError):
    pass


class Readiness(IntEnum):
    OPEN = 0
    DOCUMENT = 1
    INVOICE = 2
    PAYMENT = 3


@dataclass(frozen=True)
class Deal:
    number: int
    client: str
    amount: Decimal
    stage: str
    client_type: str
    recorded_on: date | None
    next_step_on: date | None
    comment: str


@dataclass(frozen=True)
class Context:
    today: date
    remaining_target: Decimal


@dataclass(frozen=True)
class Evidence:
    kind: str
    source: str
    on: date | None = None


@dataclass(frozen=True)
class Assessment:
    deal: Deal
    readiness: Readiness
    eligible: bool
    monthly_amount: Decimal
    payment_on: date | None
    evidence: tuple[Evidence, ...]


@dataclass(frozen=True)
class Recommendation:
    place: int
    assessment: Assessment
    action: str


@dataclass(frozen=True)
class Report:
    context: Context
    recommendations: tuple[Recommendation, ...]
    short_reason: str | None

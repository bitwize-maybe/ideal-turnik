from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from csv_input import parse_csv
from domain import Context, InputError, Report
from ranking import rank


@dataclass(frozen=True)
class AnalysisRequest:
    csv_bytes: bytes
    today: date
    remaining_target: Decimal


def analyze(request: AnalysisRequest) -> Report:
    if type(request.today) is not date:
        raise InputError("Укажите корректную дату анализа.")
    target = request.remaining_target
    if not isinstance(target, Decimal) or not target.is_finite() or target < 0:
        raise InputError("Остаток плана должен быть неотрицательной суммой в рублях.")
    return rank(parse_csv(request.csv_bytes), Context(request.today, target))

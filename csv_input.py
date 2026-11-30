import csv
import re
from datetime import date
from decimal import Decimal
from io import StringIO

from domain import Deal, InputError


HEADERS = {
    "number": ("№", "Номер сделки", "Номер", "№ сделки", "ID сделки"),
    "client": ("Клиент", "Имя клиента", "Название клиента"),
    "amount": ("Сумма", "Сумма сделки", "Сумма, руб.", "Сумма, ₽", "Сумма (руб.)", "Сумма сделки, руб."),
    "stage": ("Этап", "Стадия", "Статус", "Этап сделки"),
    "client_type": ("Тип клиента", "Тип заказчика", "Категория клиента"),
    "recorded_on": ("Дата записи", "Дата последнего контакта", "Последний контакт", "Дата контакта", "Дата комментария"),
    "next_step_on": ("Дата следующего шага", "Следующий шаг (дата)", "Дата следующего действия"),
    "comment": ("Комментарий менеджера", "Комментарий", "Последний комментарий", "Примечание"),
}


def parse_money(value: str) -> Decimal:
    compact = "".join(value.split()).replace(",", ".")
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", compact):
        raise ValueError
    return Decimal(compact)


def parse_date(value: str) -> date:
    if re.fullmatch(r"[0-9]{1,2}\.[0-9]{1,2}\.[0-9]{4}", value):
        day, month, year = map(int, value.split("."))
        return date(year, month, day)
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return date.fromisoformat(value)
    raise ValueError


def parse_number(value: str) -> int:
    if not re.fullmatch(r"[0-9]+", value) or (number := int(value)) == 0:
        raise ValueError
    return number


def parse_csv(data: bytes) -> tuple[Deal, ...]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InputError("CSV должен быть в кодировке UTF-8.") from None

    source = StringIO(text, newline="")
    first_line = source.readline()
    source.seek(0)
    delimiter = max(
        (",", ";"),
        key=lambda separator: len(next(csv.reader([first_line], delimiter=separator), [])),
    )
    reader = csv.DictReader(source, delimiter=delimiter, strict=True)
    line = 1
    try:
        headers = reader.fieldnames or []
        names = {header.strip().casefold().replace("ё", "е"): header for header in headers}
        if len(names) != len(headers):
            raise InputError("Строка 1: заголовки CSV не должны повторяться.")
        columns = {}
        for field, aliases in HEADERS.items():
            matches = [names[alias.casefold().replace("ё", "е")] for alias in aliases
                       if alias.casefold().replace("ё", "е") in names]
            if len(matches) != 1:
                problem = "не найден" if not matches else "указан неоднозначно"
                raise InputError(f"Строка 1: заголовок «{aliases[0]}» {problem}.")
            columns[field] = matches[0]

        deals = []
        seen = set()
        while True:
            line = reader.line_num + 1
            position = source.tell()
            while (raw_line := source.readline()) and not raw_line.strip("\r\n"):
                line += 1
            source.seek(position)
            row = next(reader, None)
            if row is None:
                break
            if None in row:
                raise InputError(f"Строка {line}: слишком много полей CSV; проверьте кавычки и разделитель.")

            def field(key, convert=str, *, blank=False):
                column = columns[key]
                value = row[column]
                if value is not None:
                    if not value.strip() and blank:
                        return None
                    if value.strip():
                        try:
                            return convert(value if key in {"client", "comment"} else value.strip())
                        except ValueError:
                            pass
                raise InputError(f"Строка {line}: неверное или пустое поле «{column.strip()}».")

            number = field("number", parse_number)
            if number in seen:
                raise InputError(f"Строка {line}: поле «{columns['number'].strip()}» — номер {number} повторяется.")
            seen.add(number)
            deals.append(Deal(
                number, field("client"), field("amount", parse_money), field("stage"),
                field("client_type"), field("recorded_on", parse_date, blank=True),
                field("next_step_on", parse_date, blank=True), field("comment", blank=True) or "",
            ))
        return tuple(deals)
    except csv.Error:
        raise InputError(f"Строка {line}: нарушен формат CSV.") from None

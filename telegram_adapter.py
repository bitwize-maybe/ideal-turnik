import logging
import re
from collections.abc import Awaitable, Callable
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.error import TelegramError
from telegram.ext import ContextTypes

from application import AnalysisRequest, InputError
from csv_input import parse_date, parse_money
from domain import Report


DEFAULT_TARGET = Decimal("1550000")
START_TEXT = (
    "Пришлите CSV с листа «Сделки» как документ. "
    "Пример подписи: дата=13.11.2026 план=1550000. "
    "Оба параметра необязательны: по умолчанию используются сегодняшняя дата "
    "по Москве и остаток плана 1 550 000 ₽."
)
logger = logging.getLogger(__name__)
Handler = Callable[[Update, ContextTypes.DEFAULT_TYPE], Awaitable[None]]


def moscow_today() -> date:
    return datetime.now(ZoneInfo("Europe/Moscow")).date()


def parse_caption(caption: str | None, default_date: date) -> tuple[date, Decimal]:
    today, target = default_date, DEFAULT_TARGET
    caption = (caption or "").strip().casefold()
    if not caption:
        return today, target
    parts = re.split(r"(?:^|\s+)([\w-]+)\s*=\s*", caption)
    if parts[0]:
        raise InputError("Используйте подпись вида: дата=13.11.2026 план=1550000.")

    seen = set()
    for key, value in zip(parts[1::2], parts[2::2]):
        if key not in {"дата", "план"}:
            raise InputError("В подписи поддерживаются только параметры «дата» и «план».")
        if key in seen:
            raise InputError(f"Параметр «{key}» указан дважды.")
        seen.add(key)
        try:
            if key == "дата":
                today = parse_date(value.strip())
            else:
                target = parse_money(value)
        except ValueError:
            if key == "дата":
                raise InputError("Укажите корректную дату, например дата=13.11.2026.") from None
            raise InputError("План должен быть неотрицательной суммой в рублях, например план=1550000.") from None
    return today, target


def rubles(value: Decimal) -> str:
    text = format(value, ",f")
    whole, _, fraction = text.partition(".")
    fraction = fraction.rstrip("0")
    return whole.replace(",", " ") + ("," + fraction if fraction else "") + " ₽"


def render_report(report: Report) -> str:
    lines = [f"Дата: {report.context.today:%d.%m.%Y}",
             f"Остаток месячного плана: {rubles(report.context.remaining_target)}"]
    numbers = []
    for recommendation in report.recommendations:
        deal = recommendation.assessment.deal
        numbers.append(str(deal.number))
        client = " ".join(deal.client.split())
        lines.append(f"{recommendation.place}. № {deal.number} — {client} — {rubles(deal.amount)}. "
                     f"Действие: {recommendation.action}")
    if report.short_reason:
        lines.append(report.short_reason)
    lines.append("Итог: " + (", ".join(numbers) or "—"))
    return "\n".join(lines)


def message_chunks(text: str):
    limit = 2000
    while len(text) > limit:
        end = text.rfind("\n", 0, limit + 1)
        if end > 0:
            yield text[:end]
            text = text[end + 1:]
        else:
            yield text[:limit]
            text = text[limit:]
    if text:
        yield text


def make_document_handler(
    analyze: Callable[[AnalysisRequest], Report],
    allowed_chat_ids: frozenset[int],
    today: Callable[[], date] = moscow_today,
) -> Handler:
    async def handle(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
        chat, message = update.effective_chat, update.effective_message
        if chat is None or message is None or message.document is None:
            return
        if allowed_chat_ids and chat.id not in allowed_chat_ids:
            return
        try:
            analysis_date, target = parse_caption(message.caption, today())
            file = await message.document.get_file()
            data = await file.download_as_bytearray()
            report = analyze(AnalysisRequest(bytes(data), analysis_date, target))
            reply = render_report(report)
        except InputError as exc:
            reply = f"Ошибка входных данных: {exc}"
        except TelegramError:
            logger.warning("Не удалось скачать документ из Telegram.")
            reply = "Не удалось скачать документ. Попробуйте отправить его снова."

        try:
            for chunk in message_chunks(reply):
                await message.reply_text(chunk, parse_mode=None)
        except TelegramError:
            logger.warning("Не удалось отправить ответ в Telegram.")

    return handle


def make_start_handler(allowed_chat_ids: frozenset[int]) -> Handler:
    async def start(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
        chat, message = update.effective_chat, update.effective_message
        if chat is None or message is None:
            return
        if allowed_chat_ids and chat.id not in allowed_chat_ids:
            return
        try:
            await message.reply_text(START_TEXT, parse_mode=None)
        except TelegramError:
            logger.warning("Не удалось отправить инструкцию в Telegram.")

    return start

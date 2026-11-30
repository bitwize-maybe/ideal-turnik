import re
from calendar import monthrange
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from functools import partial
from typing import Any

from domain import Assessment, Context, Deal, Evidence, Readiness, Recommendation, Report


@dataclass(frozen=True)
class NormalizedDeal:
    deal: Deal
    stage: str
    client_type: str
    notes: tuple[tuple[str, str], ...]


DAY = timedelta(days=1)
ZERO = Decimal(0)
DATE = r"(?<!\d)(\d{4}-\d{2}-\d{2}|\d{1,2}[./]\d{1,2}(?:[./]\d{4})?)(?!\d)"
MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
PAID = r"\b(?:полностью (?:оплатил[аи]?|оплачен[аоы]?)|оплатил[аи]? полностью|оплачен[аоы]? полностью|оплата (?:полностью )?поступила|деньги (?:получены|поступили)|оплачено в полном объеме)\b|\bоплата (?:пришла|поступила) 100\s*%"
UNPAID = r"\b(?:не оплат\w*|не оплачен\w*|оплат\w* не (?:поступ\w*|будет|подтверд\w*)|денег нет|не будет оплачивать)\b"
PAYMENT = r"\b(?:оплат(?:ит|ят|им)|перевед(?:ет|ут|ем) (?:деньги|оплату)|обеща\w* (?:полную )?оплат\w*|подтверд\w* (?:дату )?оплаты|(?:согласован\w*|подтвержден\w*) (?:срок|дата) оплаты|оплата (?:будет|согласована|подтверждена)|по контракту (?:оплата|оплатят)|срок оплаты по контракту)\b"
WAIT = r"\b(?:прос\w*|попрос\w*|жд\w*|ожида\w*|запрос\w*|нуж(?:ен|на|ны|но))\b"
TERMINAL = {
    "duplicate": r"\b(?:дубль|дубликат|дублирует|дублирующая сделка)\b",
    "lost": r"\b(?:проигран\w*|закрыт\w* без сделки|клиент отказал\w*|выбрали другого поставщика|купил[аи]? у конкурента|сделка не состоялась)\b",
}


def clean(text: str) -> str:
    text = text.casefold().replace("ё", "е").replace("–", "-").replace("—", "-")
    text = re.sub(r"(?<!\d)[./-]|[./-](?!\d)", " ", text)
    return " ".join(re.sub(r"[^\w.%/,-]+", " ", text).split())


def normalize(deals: tuple[Deal, ...]) -> tuple[NormalizedDeal, ...]:
    result = []
    for deal in deals:
        fragments = re.split(r"[;!?\n]+|(?<!\d)\.|\.(?!\d)", deal.comment)
        notes = tuple((fragment.strip(), clean(fragment)) for fragment in fragments if fragment.strip())
        result.append(NormalizedDeal(deal, clean(deal.stage), clean(deal.client_type), notes))
    return tuple(result)


def deadline(text: str, recorded: date | None) -> date | None:
    match = re.search(DATE, text)
    if match:
        value = match[1]
        try:
            if "-" in value:
                return date.fromisoformat(value)
            day, month, *year = map(int, re.split(r"[./]", value))
            if year or recorded:
                return date(year[0] if year else recorded.year, month, day)
            return None
        except ValueError:
            return None
    named = re.search(r"\b(\d{1,2}) (" + "|".join(MONTHS) + r")(?: (\d{4}))?\b", text)
    if named:
        try:
            if named[3] or recorded:
                return date(int(named[3]) if named[3] else recorded.year, MONTHS.index(named[2]) + 1, int(named[1]))
            return None
        except ValueError:
            return None
    if recorded is None:
        return None
    if re.search(r"\b(?:послезавтра|завтра|сегодня)\b", text):
        offset = 2 if "послезавтра" in text else int("завтра" in text)
        return recorded + offset * DAY
    if re.search(r"\b(?:на этой неделе|до конца (?:этой )?недели)\b", text):
        return recorded + (6 - recorded.weekday()) * DAY
    if re.search(r"\b(?:на следующей неделе|до конца следующей недели)\b", text):
        return recorded + (13 - recorded.weekday()) * DAY
    return None


def workdays(start: date, days: int) -> date:
    while days:
        start += DAY
        if start.weekday() < 5:
            days -= 1
    return start


def assess_deal(item: NormalizedDeal, context: Context) -> Assessment:
    deal = item.deal
    today = context.today
    month_end = today.replace(day=monthrange(today.year, today.month)[1])
    government = bool(re.search(r"\b(?:гос\w*|бюджет\w*|муниципальн\w*|мбу|гбу|мку|фку|фгбу)\b", item.client_type))
    facts: list[Evidence] = []

    def add(kind: str, source: str, on: date | None = None) -> None:
        facts.append(Evidence(kind, source, on))

    def last(kind: str) -> Evidence | None:
        return next((fact for fact in reversed(facts) if fact.kind == kind), None)

    if government:
        add("government", deal.client_type)
    for kind, pattern in TERMINAL.items():
        if re.fullmatch(pattern, item.stage):
            add(kind, deal.stage)
    if re.fullmatch(r"(?:сделка )?(?:полностью )?оплачен[аоы]?|оплата получена|оплата поступила", item.stage):
        add("paid", deal.stage)
    if re.fullmatch(r"(?:кп|предложение|условия|заказ) согласован[оы]?", item.stage):
        add("agreed", deal.stage)
    if re.fullmatch(r"счет запрошен|запрос счета", item.stage):
        add("invoice_requested", deal.stage)
    if re.fullmatch(r"счет выставлен|счет отправлен", item.stage):
        add("invoice_sent", deal.stage)

    for source, text in item.notes:
        for kind, pattern in TERMINAL.items():
            if re.search(pattern, text) and not re.search(r"\b(?:не|возможно|похоже на|проверить|вероятно)\b.*" + pattern, text):
                add(kind, source)

        unpaid = re.search(UNPAID, text)
        if unpaid:
            add("unpaid", source)
        if re.search(PAID, text) and not unpaid and not re.search(r"\b(?:частичн\w*|аванс|если|когда|проверить|не вся)\b", text):
            add("paid", source)

        secretary = bool(re.search(r"\bсекретар\w*\b", text))
        decision_unconfirmed = secretary and not re.search(r"\b(?:владелец|собственник|директор) (?:сам )?(?:согласовал|подтвердил|одобрил)\b", text)
        if decision_unconfirmed:
            add("decision_unconfirmed", source)
        agreement = re.search(r"\b(?:согласовал\w*|одобрил\w*|принял\w*) (?:кп|предложение|условия|заказ)|\b(?:кп|предложение|условия|заказ) (?:окончательно )?(?:согласован\w*|одобрен\w*|устраивает|устраивают|подходит)\b", text)
        if agreement and not decision_unconfirmed and not re.search(r"\b(?:не|если|пока)\b[^,]*$", text[:agreement.start()]):
            add("agreed", source)

        for clause in re.split(r",(?!\d)|\bно\b", text):
            payment = re.search(PAYMENT, clause)
            if not payment or decision_unconfirmed:
                continue
            before = clause[:payment.start()]
            after = clause[payment.end():]
            if re.search(r"\b(?:не|если|мы|поставщик|менеджер|возможно|планируем)\b", before) or re.search(r"\bесли\b", after):
                continue
            tail = re.split(r"\b(?:поставк\w*|достав\w*|отгруз\w*|бюджет\w*|позвон\w*|звон\w*)\b", after, maxsplit=1)[0]
            on = deadline(tail, deal.recorded_on)
            if not on:
                adjacent = re.search(DATE + r"\s*$", before)
                if adjacent:
                    on = deadline(adjacent[1], deal.recorded_on)
            add("payment", source, on)
            if government and re.search(r"\b(?:по контракту|согласно контракту|в подписанном контракте)\b", clause):
                add("contract_payment", source, on)

        missing = re.search(r"\bсчет (?:еще )?не (?:выставлен|отправлен)\b", text)
        sent = re.search(r"\b(?:счет (?:выставлен|отправлен)|(?:выставили|отправили) счет)\b", text)
        if missing:
            add("invoice_missing", source)
        elif sent and not re.search(r"\b(?:не|если)\b[^,]*$", text[:sent.start()]):
            tail = re.match(r"\s*(?:от\s+)?" + DATE, text[sent.end():].lstrip(" ,:-"))
            add("invoice_sent", source, deadline(tail[1], deal.recorded_on) if tail else None)

        for phrase in re.split(r",(?!\d)|\bно\b", text):
            if re.search(r"\b(?:не (?:прос\w*|попрос\w*|жд\w*|запрос\w*|нуж\w*)|не требуется)\b", phrase):
                continue
            if re.search(r"\b(?:выставляйте|выставьте|пришлите|отправьте|направьте)\s+(?:нам\s+)?счет\b", phrase):
                add("invoice_requested", source)
            if re.search(r"\b(?:пришлите|отправьте|направьте)\s+(?:нам\s+)?(?:кп|коммерческ\w* предложени\w*)\b", phrase):
                add("proposal_requested", source)
            if re.search(WAIT, phrase):
                if re.search(r"\bсчет[а-я]*\b", phrase) and not re.search(r"\b(?:оплатить|оплате|оплаты|позже)\s+счет\b", phrase):
                    add("invoice_requested", source)
                if re.search(r"\b(?:договор\w*|спецификаци\w*|перерасчет\w*|пересчет\w*|пересчита\w*|уточненн\w* кп|обновленн\w* кп|документ\w*|чертеж\w*|смет\w*)\b", phrase):
                    add("document_requested", source)
                if re.search(r"\b(?:кп|коммерческ\w* предложени\w*)\b", phrase):
                    add("proposal_requested", source)
        if government and re.search(r"\bзавхоз\w*\b.*\bдоговор\w*\b|\bдоговор\w*\b.*\bзавхоз\w*\b", text):
            add("government_contract", source)

        later = re.search(r"\b(?:прос\w*|попрос\w*)\s+(?:пока не звонить|вернуться|связаться|перезвонить|не беспокоить)|\bвернуться к (?:вопросу|сделке)\s+(?:после|в)\b", text)
        if later:
            on = deadline(text[later.end():], deal.recorded_on) or deal.next_step_on
            add("come_back", source, on)

        if re.search(r"\b(?:отсроч\w*|постоплат\w*|оплата после (?:поставки|доставки|приемки))\b", text) and not re.search(r"\b(?:без отсроч\w*|не нужн\w* отсроч\w*|отказал\w* от отсроч\w*)\b", text):
            add("deferred_terms", source)
        if government and re.search(r"\b(?:по контракту|согласно контракту|в подписанном контракте)\b", text):
            if re.search(r"\b(?:полная предоплата|100\s*%\s*предоплат\w*)\b", source.casefold()):
                add("contract_prepayment", source)

        for discount in re.finditer(r"\bскидк[а-я]*\s*(?:в\s+)?(\d+(?:[,.]\d+)?)\s*%", source.casefold()):
            if Decimal(discount[1].replace(",", ".")) > 7:
                add("large_discount", source)
        if re.search(r"\b(?:руководитель|директор) (?:уже )?(?:согласовал|одобрил) скидк\w*|\bскидк\w* (?:согласована|одобрена) руководител\w*\b", text):
            add("discount_approved", source)

        delivery = re.search(r"\b(?:достав\w*|поставк\w*|привез\w*|поставить)\b", text)
        if delivery and re.search(r"\b(?:до|к|не позднее|нужно|хочет|просит|требует|желаем\w*)\b", text):
            tail = re.split(r",(?!\d)|\b(?:оплат\w*|позвон\w*|звон\w*|но)\b", text[delivery.end():], maxsplit=1)[0]
            if on := deadline(tail, deal.recorded_on):
                add("delivery_deadline", source, on)

        step = re.search(r"\b(?:позвонить|перезвонить|связаться|уточнить|подготовить|выставить|отправить|направить|пересчитать|согласовать|проверить)\b.*", text)
        if step and not later and not re.search(r"\b(?:прос\w*|попрос\w*|не)\b[^,]*$", text[:step.start()]):
            prefix = re.match(DATE + r"\s*$", text[:step.start()])
            if prefix:
                on = deadline(prefix[1], deal.recorded_on)
            else:
                on = deal.next_step_on or deadline(step[0], deal.recorded_on)
            if on:
                add("scheduled_action", source, on)

    payment_status = next((fact for fact in reversed(facts) if fact.kind in {"payment", "unpaid"}), None)
    payment_on = payment_status.on if payment_status and payment_status.kind == "payment" else None
    invoice = last("invoice_sent")
    invoice_activity = next((f.kind for f in reversed(facts) if f.kind in {"invoice_sent", "invoice_missing", "invoice_requested"}), None)
    invoice_due = invoice_activity in {"invoice_missing", "invoice_requested"} and bool(last("invoice_requested"))
    expired = bool(invoice and invoice.on and invoice_activity == "invoice_sent" and today > workdays(invoice.on, 5))
    if expired:
        add("invoice_expired", invoice.source, invoice.on)
    delivery = last("delivery_deadline")
    if delivery and delivery.on:
        payment_start = max(today, payment_on or today)
        if delivery.on < workdays(payment_start, 12):
            add("delivery_impossible", delivery.source, delivery.on)
        elif delivery.on < workdays(payment_start, 19):
            add("delivery_tight", delivery.source, delivery.on)
    large_discount = last("large_discount")
    if large_discount and not last("discount_approved"):
        add("discount_blocked", large_discount.source)
    deferred = last("deferred_terms")
    if deferred and (not government or not (last("contract_payment") or last("contract_prepayment"))):
        add("terms_blocked", deferred.source)

    document = last("document_requested") or last("government_contract")
    if invoice_due or expired:
        add("invoice_action", (last("invoice_requested") if invoice_due else invoice).source)
    pending = invoice_due or expired or document or last("proposal_requested")
    scheduled = last("scheduled_action")
    later = last("come_back")
    postponed = bool(later and later.on and later.on > today and not pending and not (scheduled and scheduled.on == today))
    if postponed:
        add("postponed", later.source, later.on)
    eligible = not (postponed or any(last(kind) for kind in ("paid", "duplicate", "lost")))

    near_payment = bool(payment_on and today <= payment_on <= min(month_end, today + 7 * DAY))
    blocked = any(last(kind) for kind in ("delivery_impossible", "discount_blocked", "terms_blocked"))
    if near_payment and not blocked and not expired:
        readiness = Readiness.PAYMENT
    elif invoice_due and last("agreed") and not blocked:
        readiness = Readiness.INVOICE
    elif pending and (invoice_due or expired or document) and not blocked:
        readiness = Readiness.DOCUMENT
    else:
        readiness = Readiness.OPEN

    contract_payment = last("contract_payment")
    contract_in_month = contract_payment and contract_payment.on and today <= contract_payment.on <= month_end
    government_unknown = government and not (contract_in_month or last("contract_prepayment"))
    late_contract = contract_payment and contract_payment.on and contract_payment.on > month_end
    monthly_amount = ZERO if government_unknown or late_contract or (payment_on and payment_on > month_end) else deal.amount
    return Assessment(deal, readiness, eligible, monthly_amount, payment_on, tuple(facts))


def assess_evidence(deals: tuple[NormalizedDeal, ...], *, context: Context) -> tuple[Assessment, ...]:
    return tuple(assess_deal(deal, context) for deal in deals)


def keep_eligible(assessments: tuple[Assessment, ...]) -> tuple[Assessment, ...]:
    return tuple(item for item in assessments if item.eligible)


def select_five(assessments: tuple[Assessment, ...], *, context: Context) -> tuple[Assessment, ...]:
    candidates = list(assessments)
    selected = []
    remaining = context.remaining_target
    for _ in range(min(5, len(candidates))):
        def priority(item: Assessment) -> tuple[int, Decimal, int, int]:
            amount = min(item.monthly_amount, remaining) if remaining else item.monthly_amount
            payment_order = -item.payment_on.toordinal() if item.payment_on else -date.max.toordinal() - 1
            return item.readiness, amount, payment_order, -item.deal.number

        best = max(candidates, key=priority)
        selected.append(best)
        candidates.remove(best)
        remaining -= min(best.monthly_amount, remaining)
    return tuple(selected)


def action_today(item: Assessment, context: Context) -> str:
    facts = {fact.kind: fact for fact in item.evidence}
    for kind, action in (
        ("delivery_impossible", "Согласовать с клиентом выполнимую дату поставки."),
        ("discount_blocked", "Согласовать скидку с руководителем."),
        ("terms_blocked", "Подготовить договор с завхозом и уточнить в нём условия оплаты." if "government_contract" in facts else "Уточнить условия оплаты по контракту." if "government" in facts else "Согласовать с клиентом полную предоплату."),
        ("invoice_expired", "Обновить и отправить счёт клиенту."),
        ("invoice_action", "Выставить и отправить запрошенный счёт."),
        ("government_contract", "Подготовить договор с завхозом и уточнить в нём условия оплаты."),
        ("delivery_tight", "Уточнить срок изготовления и доставки перед обещанием даты клиенту."),
    ):
        if kind in facts:
            return action
    if scheduled := facts.get("scheduled_action"):
        if scheduled.on == context.today:
            return "Выполнить шаг из записи: «" + " ".join(scheduled.source.split()) + "»."
    if document := facts.get("document_requested"):
        return "Подготовить запрошенный документ или перерасчёт: «" + " ".join(document.source.split()) + "»."
    if "proposal_requested" in facts:
        if re.search(r"\bпотребност\w* не (?:выяснял\w*|уточнял\w*)\b", clean(item.deal.comment)):
            return "Уточнить потребность клиента, затем подготовить КП."
        return "Подготовить и отправить запрошенное коммерческое предложение."
    if item.payment_on == context.today:
        return "Проверить поступление обещанной оплаты."
    if item.readiness == Readiness.PAYMENT and "invoice_sent" in facts:
        return "Уточнить у плательщика статус оплаты выставленного счёта."
    return "не уверен, что делать"


def build_report(selected: tuple[Assessment, ...], *, context: Context) -> Report:
    recommendations = tuple(Recommendation(place, item, action_today(item, context))
                            for place, item in enumerate(selected, 1))
    reason = None
    if not recommendations:
        reason = "Нет подходящих сделок: выгрузка пуста или все сделки исключены либо отложены."
    elif len(recommendations) < 5:
        reason = "Меньше пяти сделок: показаны все открытые сделки, которые не исключены и не отложены."
    return Report(context, recommendations, reason)


def pipe(value: Any, *stages: Callable[[Any], Any]) -> Any:
    for stage in stages:
        value = stage(value)
    return value


def rank(deals: tuple[Deal, ...], context: Context) -> Report:
    return pipe(
        deals,
        normalize,
        partial(assess_evidence, context=context),
        keep_eligible,
        partial(select_five, context=context),
        partial(build_report, context=context),
    )

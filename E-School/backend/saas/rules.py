"""Pure business rules: card-data guard (FR-18) and calendar arithmetic (FR-13)."""
import calendar
import datetime as dt
import re

from django.utils import timezone

from .api import fail

_CANDIDATE = re.compile(r'(?:\d[ -]?){13,19}')
_CVV = re.compile(r'\b(cvv|cvc|cvv2|security code)\b\W{0,5}\d{3,4}\b', re.I)


def _luhn(digits):
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def contains_card_data(text):
    if not isinstance(text, str):
        return False
    for candidate in _CANDIDATE.findall(text):
        digits = re.sub(r'\D', '', candidate)
        if 13 <= len(digits) <= 19 and _luhn(digits):
            return True
    return bool(_CVV.search(text))


def reject_card_data(fields):
    """We never accept full card numbers or CVVs in support, cancellation, refund or ticket text."""
    for name, value in fields.items():
        if contains_card_data(value):
            fail(422, 'Please remove card details. We never need your full card number or CVV — card payments are handled by our payment provider.',
                 {name: 'Looks like card details. Please remove them.'})


def add_months(value, months):
    month = value.month - 1 + months
    year = value.year + month // 12
    month = month % 12 + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return value.replace(year=year, month=month, day=day)


def is_workday(day, holidays):
    return day.weekday() < 5 and day not in holidays


def add_workdays(start, count, holidays=frozenset()):
    """Adds working days (Mon–Fri, excluding holidays) using local Pakistan dates; keeps the time of day."""
    local = timezone.localtime(start) if timezone.is_aware(start) else start
    added = 0
    while added < count:
        local += dt.timedelta(days=1)
        if is_workday(local.date(), holidays):
            added += 1
    return local

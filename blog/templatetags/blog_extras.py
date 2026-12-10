from __future__ import annotations

from datetime import date, datetime

import jdatetime
from django import template
from django.utils import timezone

register = template.Library()

_PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


@register.filter(name="persian_digits")
def persian_digits(value: object) -> str:
    """Convert ASCII digits in value to Persian numerals."""
    if value is None:
        return ""
    return str(value).translate(_PERSIAN_DIGITS)


@register.filter(name="jalali_date")
def jalali_date(value: datetime | date | None) -> str:
    """Format a datetime or date in Persian Jalali format like '۲۰ آذر ۱۴۰۵'."""
    if not value:
        return ""
    if isinstance(value, datetime):
        local_dt = timezone.localtime(value) if timezone.is_aware(value) else value
        j_dt = jdatetime.datetime.fromgregorian(datetime=local_dt)
    elif isinstance(value, date):
        j_dt = jdatetime.date.fromgregorian(date=value)
    else:
        return str(value)

    month_name = j_dt.j_months_fa[j_dt.month - 1]
    formatted = f"{j_dt.day} {month_name} {j_dt.year}"
    return formatted.translate(_PERSIAN_DIGITS)


@register.filter(name="issue_num")
def issue_num(value: int | str) -> str:
    """Format a row index as zero-padded editorial issue number like '01', '02'."""
    try:
        num = int(value)
        return f"{num:02d}"
    except (TypeError, ValueError):
        return str(value)

import re
from datetime import date
from decimal import Decimal, InvalidOperation


def is_valid_email(email: str) -> bool:
    return bool(email and re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email.strip()))


def is_valid_mobile(mobile: str) -> bool:
    return bool(mobile and re.fullmatch(r'\d{10}', mobile.strip()))


def parse_decimal(value, label: str, min_val=None, max_val=None, required: bool = False):
    raw = '' if value is None else str(value).strip()
    if not raw:
        if required:
            raise ValueError(f'{label} is required.')
        return None
    try:
        dec = Decimal(raw)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f'{label} must be a valid number.') from exc
    if min_val is not None and dec < Decimal(str(min_val)):
        raise ValueError(f'{label} cannot be less than {min_val}.')
    if max_val is not None and dec > Decimal(str(max_val)):
        raise ValueError(f'{label} cannot exceed {max_val}.')
    return dec


def parse_int(value, label: str, min_val=None, max_val=None, required: bool = False):
    raw = '' if value is None else str(value).strip()
    if not raw:
        if required:
            raise ValueError(f'{label} is required.')
        return None
    try:
        num = int(raw)
    except ValueError as exc:
        raise ValueError(f'{label} must be a whole number.') from exc
    if min_val is not None and num < min_val:
        raise ValueError(f'{label} cannot be less than {min_val}.')
    if max_val is not None and num > max_val:
        raise ValueError(f'{label} cannot exceed {max_val}.')
    return num


def parse_date_value(value, label: str, required: bool = False):
    raw = '' if value is None else str(value).strip()
    if not raw:
        if required:
            raise ValueError(f'{label} is required.')
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f'{label} must be a valid date (YYYY-MM-DD).') from exc

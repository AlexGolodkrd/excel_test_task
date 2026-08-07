# Нормализация отдельных полей заказа.
# Каждая функция возвращает (значение, текст_ошибки).
# Если error is None - все ок, иначе значение считается невалидным
# и строка целиком уходит в лист "Ошибки".
from __future__ import annotations

import difflib
import re
from datetime import date, datetime
from typing import Optional, Tuple

from . import constants as C

NormResult = Tuple[Optional[object], Optional[str]]


# --- Дата ---
_DATE_DMY_DOT = re.compile(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$")
_DATE_DMY_DASH = re.compile(r"^(\d{1,2})-(\d{1,2})-(\d{4})$")
_DATE_YMD_SLASH = re.compile(r"^(\d{4})/(\d{1,2})/(\d{1,2})$")
_DATE_MONTH_DAY_YEAR = re.compile(r"^([а-яё]+)\s+(\d{1,2})\s+(\d{4})$", re.IGNORECASE)  # "май 15 2026"
_DATE_DAY_MONTH_YEAR = re.compile(r"^(\d{1,2})\s+([а-яё]+)\s+(\d{4})$", re.IGNORECASE)  # "27 мая 2026"


def normalize_date(raw: object) -> NormResult:
    if raw is None:
        return None, "Дата не заполнена"

    # openpyxl может отдать готовый datetime/date, если ячейка в формате даты
    if isinstance(raw, datetime):
        raw = raw.date()
    if isinstance(raw, date):
        if not (C.MIN_VALID_YEAR <= raw.year <= C.MAX_VALID_YEAR):
            return None, f"Дата вне допустимого диапазона годов: {raw.isoformat()}"
        return raw, None

    text = str(raw).strip()
    if not text:
        return None, "Дата не заполнена"

    day = month = year = None

    m = _DATE_DMY_DOT.match(text) or _DATE_DMY_DASH.match(text)
    if m:
        day, month, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
    elif m := _DATE_YMD_SLASH.match(text):
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    elif m := _DATE_MONTH_DAY_YEAR.match(text):
        month_name, day_s, year_s = m.group(1).lower(), m.group(2), m.group(3)
        month = C.RU_MONTHS_NOMINATIVE.get(month_name)
        if month is not None:
            day, year = int(day_s), int(year_s)
    elif m := _DATE_DAY_MONTH_YEAR.match(text):
        day_s, month_name, year_s = m.group(1), m.group(2).lower(), m.group(3)
        month = C.RU_MONTHS_GENITIVE.get(month_name)
        if month is not None:
            day, year = int(day_s), int(year_s)

    if day is None or month is None or year is None:
        return None, f"Не удалось распознать формат даты: '{text}'"

    try:
        parsed = date(year, month, day)
    except ValueError:
        return None, f"Календарно некорректная дата: '{text}'"

    if not (C.MIN_VALID_YEAR <= parsed.year <= C.MAX_VALID_YEAR):
        return None, f"Дата вне допустимого диапазона годов: '{text}'"

    return parsed, None


# --- Статус заказа ---
def normalize_status(raw: object) -> NormResult:
    if raw is None:
        return None, "Статус не заполнен"

    text = str(raw).strip()
    if not text:
        return None, "Статус не заполнен"

    if "?" in text:
        return None, f"Неоднозначный статус (содержит '?'): '{text}'"

    normalized = text.lower()

    if normalized in C.DONE_STATUSES:
        return "Выполнен", None
    if normalized in C.CANCELLED_STATUSES:
        return ("Отказ клиента" if normalized == "отказ клиента" else "Отменен"), None
    if normalized in C.NEUTRAL_STATUSES:
        return text.strip().capitalize(), None

    return None, f"Неизвестный статус заказа: '{text}'"


# --- Сумма ---
def normalize_amount(raw: object) -> NormResult:
    if raw is None:
        return None, "Сумма не заполнена"

    if isinstance(raw, (int, float)):
        value = float(raw)
    else:
        text = str(raw).strip()
        if not text:
            return None, "Сумма не заполнена"

        cleaned = text.replace("\xa0", " ")
        for token in C.CURRENCY_TOKENS:
            cleaned = cleaned.replace(token, "")
        cleaned = cleaned.strip().replace(" ", "").replace(",", ".")

        try:
            value = float(cleaned)
        except ValueError:
            return None, f"Сумма не является числом: '{text}'"

    if value < 0:
        return None, f"Отрицательная сумма: {value:g}"

    return value, None


# --- Мастер ---
def normalize_master(raw: object) -> NormResult:
    if raw is None:
        return None, "Мастер не указан"

    text = re.sub(r"\s+", " ", str(raw).strip())
    if not text:
        return None, "Мастер не указан"

    return text.title(), None


# --- Булевы поля (Рекламация / Фото загружено) ---
def normalize_bool(raw: object, field_name: str) -> NormResult:
    if raw is None:
        return None, f"Поле «{field_name}» не заполнено"

    text = str(raw).strip().lower()
    if not text:
        return None, f"Поле «{field_name}» не заполнено"

    if text in C.TRUE_VALUES:
        return True, None
    if text in C.FALSE_VALUES:
        return False, None

    return None, f"Некорректное значение поля «{field_name}»: '{raw}'"


# --- Город ---
def normalize_city(raw: object) -> NormResult:
    if raw is None:
        return None, "Город не указан"

    text = re.sub(r"\s+", " ", str(raw).strip())
    if not text:
        return None, "Город не указан"

    lowered = text.lower()
    if lowered in C.CITY_ALIASES:
        return C.CITY_ALIASES[lowered], None

    matches = difflib.get_close_matches(text, C.CANONICAL_CITIES, n=1, cutoff=C.CITY_FUZZY_CUTOFF)
    if matches:
        return matches[0], None

    return None, f"Не удалось нормализовать город (спорное значение): '{text}'"

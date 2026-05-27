"""
keyboards/calendar.py — Inline-календарь с навигацией по месяцам.

Компоненты:
  - CalendarCallback: CallbackData для обработки нажатий
  - generate_calendar(): генератор inline-клавиатуры календаря

Календарь поддерживает два режима (purpose):
  - "book"       → для клиента: подсвечивает даты со свободными слотами
  - "admin_del"  → для админа: подсвечивает даты где есть любые слоты
"""

from calendar import monthcalendar
from datetime import date

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


# =====================================================================
# CallbackData для календаря
# =====================================================================

class CalendarCallback(CallbackData, prefix="cal"):
    """
    Callback для inline-календаря.

    Поля:
      action:  "IGNORE" | "PREV" | "NEXT" | "DAY"
      year:    год (int)
      month:   месяц 1–12 (int)
      day:     день 1–31 (int), 0 для навигационных кнопок
      purpose: "book" (клиент) | "admin_del" (админ)
    """
    action: str
    year: int
    month: int
    day: int
    purpose: str


# =====================================================================
# Константы
# =====================================================================

MONTH_NAMES: dict[int, str] = {
    1: "Январь",   2: "Февраль",  3: "Март",
    4: "Апрель",   5: "Май",      6: "Июнь",
    7: "Июль",     8: "Август",   9: "Сентябрь",
    10: "Октябрь", 11: "Ноябрь",  12: "Декабрь",
}

WEEKDAY_LABELS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]


# =====================================================================
# Генератор календаря
# =====================================================================

def generate_calendar(
    year: int,
    month: int,
    purpose: str = "book",
    available_dates: list[date] | None = None,
    cancel_data: str = "book_cancel",
) -> InlineKeyboardMarkup:
    """
    Строит inline-календарь для выбора даты.

    Структура:
      Ряд 1:    📅 Июнь 2026         (заголовок, IGNORE)
      Ряд 2:    Пн Вт Ср Чт Пт Сб Вс (дни недели, IGNORE)
      Ряды 3+:  Дни месяца
                🟢 — дата с доступными слотами (кликабельна)
                обычное число — нет слотов / прошедшая дата (IGNORE)
      Ряд N:    [⬅️] [❌ Отмена] [➡️]

    Args:
        year:            Год (например, 2026)
        month:           Месяц 1–12
        purpose:         "book" или "admin_del"
        available_dates: Даты, которые нужно подсветить 🟢
        cancel_data:     callback_data для кнопки «Отмена»
    """
    today = date.today()
    available_set: set[date] = set(available_dates) if available_dates else set()
    buttons: list[list[InlineKeyboardButton]] = []

    # ── Ряд 1: Заголовок (Месяц Год) ────────────────────────────────
    month_name = MONTH_NAMES.get(month, str(month))
    buttons.append([
        InlineKeyboardButton(
            text=f"📅  {month_name} {year}",
            callback_data=CalendarCallback(
                action="IGNORE", year=year, month=month, day=0, purpose=purpose,
            ).pack(),
        )
    ])

    # ── Ряд 2: Дни недели ───────────────────────────────────────────
    buttons.append([
        InlineKeyboardButton(
            text=label,
            callback_data=CalendarCallback(
                action="IGNORE", year=year, month=month, day=0, purpose=purpose,
            ).pack(),
        )
        for label in WEEKDAY_LABELS
    ])

    # ── Ряды 3+: Дни месяца ─────────────────────────────────────────
    for week in monthcalendar(year, month):
        row: list[InlineKeyboardButton] = []
        for day_num in week:
            if day_num == 0:
                # Пустая ячейка (день из соседнего месяца)
                row.append(InlineKeyboardButton(
                    text=" ",
                    callback_data=CalendarCallback(
                        action="IGNORE", year=year, month=month, day=0, purpose=purpose,
                    ).pack(),
                ))
            else:
                current_date = date(year, month, day_num)

                if current_date in available_set:
                    # Дата с доступными слотами → 🟢 кликабельная
                    row.append(InlineKeyboardButton(
                        text=f"🟢 {day_num}",
                        callback_data=CalendarCallback(
                            action="DAY", year=year, month=month, day=day_num, purpose=purpose,
                        ).pack(),
                    ))
                else:
                    # Недоступная дата (прошедшая или без слотов)
                    row.append(InlineKeyboardButton(
                        text=str(day_num),
                        callback_data=CalendarCallback(
                            action="IGNORE", year=year, month=month, day=day_num, purpose=purpose,
                        ).pack(),
                    ))
        buttons.append(row)

    # ── Навигация: [⬅️] [❌ Отмена] [➡️] ────────────────────────────
    prev_month = 12 if month == 1 else month - 1
    prev_year = year - 1 if month == 1 else year
    next_month = 1 if month == 12 else month + 1
    next_year = year + 1 if month == 12 else year

    buttons.append([
        InlineKeyboardButton(
            text="⬅️",
            callback_data=CalendarCallback(
                action="PREV", year=prev_year, month=prev_month, day=0, purpose=purpose,
            ).pack(),
        ),
        InlineKeyboardButton(
            text="❌ Отмена",
            callback_data=cancel_data,
        ),
        InlineKeyboardButton(
            text="➡️",
            callback_data=CalendarCallback(
                action="NEXT", year=next_year, month=next_month, day=0, purpose=purpose,
            ).pack(),
        ),
    ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)

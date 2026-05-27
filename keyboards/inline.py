"""
keyboards/inline.py — Все Inline-клавиатуры бота.

Структура админ-панели:
  Главное меню → Подменю по разделам (Расписание, Записи, Портфолио, Контент)
"""

from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton,
)

from core.config import ADMIN_ID, CHANNEL_LINK


# =====================================================================
# Главное меню (пользовательское)
# =====================================================================

def get_main_menu_keyboard(user_id: int) -> InlineKeyboardMarkup:
    """Главное меню бота — полностью inline."""
    buttons = [
        [
            InlineKeyboardButton(text="💅 Записаться", callback_data="menu_booking"),
        ],
        [
            InlineKeyboardButton(text="💰 Прайс", callback_data="menu_price"),
            InlineKeyboardButton(text="📸 Портфолио", callback_data="menu_portfolio"),
        ],
        [
            InlineKeyboardButton(text="👤 Мои записи", callback_data="menu_my_appointments"),
            InlineKeyboardButton(text="📞 Контакты", callback_data="menu_contacts"),
        ],
    ]

    if user_id == ADMIN_ID:
        buttons.append(
            [InlineKeyboardButton(text="⚙️ Админ-панель", callback_data="menu_admin")]
        )

    return InlineKeyboardMarkup(inline_keyboard=buttons)


# =====================================================================
# Подписка на канал
# =====================================================================

def get_subscription_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура для экрана обязательной подписки."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📢 Подписаться на канал", url=CHANNEL_LINK)],
        [InlineKeyboardButton(text="✅ Я подписался", callback_data="check_sub")],
    ])


# =====================================================================
# Портфолио (пагинация)
# =====================================================================

def get_portfolio_keyboard(current_index: int, total_count: int,
                           is_admin: bool = False) -> InlineKeyboardMarkup:
    """Клавиатура для просмотра портфолио с пагинацией."""
    buttons = []

    if total_count > 1:
        nav_row = []
        if current_index > 0:
            nav_row.append(
                InlineKeyboardButton(text="⬅️", callback_data=f"portfolio:{current_index - 1}")
            )
        nav_row.append(
            InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")
        )
        if current_index < total_count - 1:
            nav_row.append(
                InlineKeyboardButton(text="➡️", callback_data=f"portfolio:{current_index + 1}")
            )
        buttons.append(nav_row)
    else:
        buttons.append([
            InlineKeyboardButton(text="🔙 В меню", callback_data="back_to_menu")
        ])

    if is_admin:
        buttons.append([
            InlineKeyboardButton(
                text="🗑 Удалить это фото",
                callback_data=f"admin_delete_photo:{current_index}"
            )
        ])

    return InlineKeyboardMarkup(inline_keyboard=buttons)


# =====================================================================
# Админ-панель — ГЛАВНОЕ МЕНЮ
# =====================================================================

def admin_main_kb() -> InlineKeyboardMarkup:
    """
    Главное меню админ-панели.
    Разделы сгруппированы по смыслу, каждый — отдельное подменю.
    """
    return InlineKeyboardMarkup(inline_keyboard=[
        # Расписание
        [
            InlineKeyboardButton(text="📅 Расписание", callback_data="admin_submenu_schedule"),
        ],
        # Записи
        [
            InlineKeyboardButton(text="📋 Записи клиентов", callback_data="admin_submenu_appointments"),
        ],
        # Портфолио
        [
            InlineKeyboardButton(text="📸 Портфолио", callback_data="admin_submenu_portfolio"),
        ],
        # Контент
        [
            InlineKeyboardButton(text="📝 Контент", callback_data="admin_submenu_content"),
        ],
        # Выход
        [
            InlineKeyboardButton(text="🔙 Назад в меню", callback_data="back_to_menu"),
        ],
    ])


# =====================================================================
# Админ: Подменю — РАСПИСАНИЕ
# =====================================================================

def admin_schedule_kb() -> InlineKeyboardMarkup:
    """Подменю управления расписанием."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🗓 Создать слоты", callback_data="admin_manage_slots")],
        [InlineKeyboardButton(text="🗑 Удалить слоты", callback_data="admin_delete_slots")],
        [InlineKeyboardButton(text="🔙 Админ-панель", callback_data="menu_admin")],
    ])


# =====================================================================
# Админ: Подменю — ЗАПИСИ КЛИЕНТОВ
# =====================================================================

def admin_appointments_submenu_kb() -> InlineKeyboardMarkup:
    """Подменю управления записями."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Все записи", callback_data="admin_appointments")],
        [InlineKeyboardButton(text="🔙 Админ-панель", callback_data="menu_admin")],
    ])


# =====================================================================
# Админ: Подменю — ПОРТФОЛИО
# =====================================================================

def admin_portfolio_kb(photos_count: int) -> InlineKeyboardMarkup:
    """Подменю управления портфолио."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=f"➕ Добавить фото",
            callback_data="admin_add_photo",
        )],
        [InlineKeyboardButton(
            text=f"📂 Управление ({photos_count} фото)",
            callback_data="admin_manage_portfolio",
        )],
        [InlineKeyboardButton(text="🔙 Админ-панель", callback_data="menu_admin")],
    ])


# =====================================================================
# Админ: Подменю — КОНТЕНТ
# =====================================================================

def admin_content_kb() -> InlineKeyboardMarkup:
    """Подменю редактирования контента (прайс, контакты)."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💰 Изменить прайс", callback_data="admin_edit_price")],
        [InlineKeyboardButton(text="📞 Изменить контакты", callback_data="admin_edit_contacts")],
        [InlineKeyboardButton(text="🔙 Админ-панель", callback_data="menu_admin")],
    ])


# =====================================================================
# Админ: Управление портфолио
# =====================================================================

def admin_portfolio_manage_kb(photos_count: int) -> InlineKeyboardMarkup:
    """Клавиатура просмотра/удаления фото портфолио."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text=f"📸 Просмотреть ({photos_count} фото)",
            callback_data="admin_view_portfolio"
        )],
        [InlineKeyboardButton(text="🔙 Назад", callback_data="admin_submenu_portfolio")],
    ])


# =====================================================================
# Админ: Слоты для удаления
# =====================================================================

def admin_slots_for_date_kb(slots: list[dict]) -> InlineKeyboardMarkup:
    """Список слотов на дату для удаления."""
    buttons = []

    if not slots:
        buttons.append([
            InlineKeyboardButton(text="📭 Слотов нет", callback_data="ignore")
        ])
    else:
        for slot in slots:
            if slot["is_booked"]:
                buttons.append([
                    InlineKeyboardButton(
                        text=f"🔒 {slot['time']} — занят",
                        callback_data="ignore",
                    )
                ])
            else:
                buttons.append([
                    InlineKeyboardButton(
                        text=f"❌ {slot['time']}",
                        callback_data=f"admin_del_slot:{slot['id']}",
                    )
                ])

    buttons.append([
        InlineKeyboardButton(text="📅 К календарю", callback_data="admin_delete_slots"),
        InlineKeyboardButton(text="🔙 Админ-панель", callback_data="menu_admin"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# =====================================================================
# Админ: Управление записями клиентов
# =====================================================================

def admin_appointments_kb(appointments: list[dict]) -> InlineKeyboardMarkup:
    """Inline-клавиатура со списком записей для админа."""
    buttons = []
    for appt in appointments:
        name = appt.get("first_name") or appt.get("username") or "Клиент"
        text = f"👤 {name} — {appt['date']} {appt['time']}"
        buttons.append([
            InlineKeyboardButton(
                text=text,
                callback_data=f"admin_appt:{appt['id']}",
            )
        ])

    buttons.append([
        InlineKeyboardButton(text="🔙 Назад", callback_data="admin_submenu_appointments"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def confirm_cancel_appt_kb(appointment_id: int) -> InlineKeyboardMarkup:
    """Подтверждение отмены записи админом."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(
                text="✅ Да, отменить",
                callback_data=f"admin_cancel_appt:{appointment_id}",
            ),
            InlineKeyboardButton(
                text="❌ Назад",
                callback_data="admin_appointments",
            ),
        ],
    ])


# =====================================================================
# Бронирование — выбор времени
# =====================================================================

def available_times_kb(times_list: list[dict]) -> InlineKeyboardMarkup:
    """Inline-кнопки с доступным временем."""
    buttons = []
    row = []
    for t in times_list:
        row.append(
            InlineKeyboardButton(
                text=f"🕐 {t['time']}",
                callback_data=f"book_time:{t['id']}",
            )
        )
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    buttons.append([
        InlineKeyboardButton(text="📅 К календарю", callback_data="book_back_to_calendar"),
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# =====================================================================
# Бронирование — подтверждение
# =====================================================================

def confirm_booking_kb() -> InlineKeyboardMarkup:
    """Кнопки подтверждения / отмены бронирования."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data="book_confirm"),
            InlineKeyboardButton(text="❌ Отмена", callback_data="book_cancel"),
        ],
    ])


# =====================================================================
# Бронирование — запрос телефона (Reply-клавиатура)
# =====================================================================

def request_contact_kb() -> ReplyKeyboardMarkup:
    """Reply-клавиатура с кнопкой отправки номера телефона."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📱 Отправить номер", request_contact=True)],
            [KeyboardButton(text="❌ Отмена")],
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


# =====================================================================
# Мои записи
# =====================================================================

def user_appointments_kb(appointments: list[dict]) -> InlineKeyboardMarkup:
    """Клавиатура со списком записей пользователя."""
    buttons = []
    for appt in appointments:
        status_emoji = "✅" if appt["status"] == "confirmed" else "⏳"
        buttons.append([
            InlineKeyboardButton(
                text=f"{status_emoji} {appt['date']} в {appt['time']}",
                callback_data=f"my_appointment:{appt['id']}",
            )
        ])

    buttons.append([
        InlineKeyboardButton(text="🔙 Назад в меню", callback_data="back_to_menu")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def appointment_detail_kb(appointment_id: int) -> InlineKeyboardMarkup:
    """Клавиатура деталей записи с кнопкой отмены."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="❌ Отменить запись",
            callback_data=f"cancel_appointment:{appointment_id}",
        )],
        [InlineKeyboardButton(text="🔙 К списку", callback_data="menu_my_appointments")],
    ])


# =====================================================================
# Отмена FSM
# =====================================================================

def cancel_fsm_kb() -> InlineKeyboardMarkup:
    """Кнопка отмены для выхода из любого FSM-состояния."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Отмена", callback_data="admin_cancel_fsm")],
    ])


# =====================================================================
# Кнопка «Назад в меню» (универсальная)
# =====================================================================

def get_back_to_menu_keyboard() -> InlineKeyboardMarkup:
    """Универсальная кнопка возврата в главное меню."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔙 Назад в меню", callback_data="back_to_menu")],
    ])

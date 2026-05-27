"""
handlers/booking.py — Логика бронирования для клиента.

FSM-флоу:
  1. 💅 Записаться → inline-календарь
  2. Навигация PREV / NEXT
  3. Выбор дня → список свободного времени
  4. Выбор времени → ввод телефона (Reply-клавиатура)
  5. Подтверждение → создание записи → уведомление админу
"""

import logging
from datetime import date, datetime

from aiogram import Router, F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InputMediaPhoto, Message

from core.config import ADMIN_ID
from database.requests import (
    cancel_appointment,
    create_appointment,
    get_available_dates_raw,
    get_available_times,
    get_slot_by_id,
    get_user_appointments,
)
from keyboards.calendar import CalendarCallback, generate_calendar
from keyboards.inline import (
    appointment_detail_kb,
    available_times_kb,
    confirm_booking_kb,
    get_back_to_menu_keyboard,
    get_main_menu_keyboard,
    request_contact_kb,
    user_appointments_kb,
)
from utils.states import UserBooking

router = Router()
logger = logging.getLogger(__name__)


# =====================================================================
# Шаг 1 — Календарь
# =====================================================================

@router.callback_query(F.data == "menu_booking")
async def cb_booking_start(callback: CallbackQuery, state: FSMContext):
    """Показ календаря со свободными датами."""
    await state.clear()

    available = await get_available_dates_raw()
    if not available:
        await callback.message.edit_text(
            "💅 <b>Запись на маникюр</b>\n\n"
            "Свободных окошек пока нет. 😔\n"
            "Администратор скоро добавит новые слоты!",
            reply_markup=get_back_to_menu_keyboard(),
        )
        await callback.answer()
        return

    today = date.today()
    await callback.message.edit_text(
        "💅 <b>Запись на маникюр</b>\n\n"
        "Выберите дату 🟢 — свободные слоты",
        reply_markup=generate_calendar(
            today.year, today.month,
            purpose="book",
            available_dates=available,
            cancel_data="book_cancel",
        ),
    )
    await state.set_state(UserBooking.select_date)
    await callback.answer()


# =====================================================================
# Навигация по календарю
# =====================================================================

@router.callback_query(
    CalendarCallback.filter((F.action == "PREV") & (F.purpose == "book")),
    UserBooking.select_date,
)
async def cb_cal_prev(callback: CallbackQuery, callback_data: CalendarCallback):
    await callback.message.edit_reply_markup(
        reply_markup=generate_calendar(
            callback_data.year, callback_data.month,
            purpose="book",
            available_dates=await get_available_dates_raw(),
            cancel_data="book_cancel",
        ),
    )
    await callback.answer()


@router.callback_query(
    CalendarCallback.filter((F.action == "NEXT") & (F.purpose == "book")),
    UserBooking.select_date,
)
async def cb_cal_next(callback: CallbackQuery, callback_data: CalendarCallback):
    await callback.message.edit_reply_markup(
        reply_markup=generate_calendar(
            callback_data.year, callback_data.month,
            purpose="book",
            available_dates=await get_available_dates_raw(),
            cancel_data="book_cancel",
        ),
    )
    await callback.answer()


@router.callback_query(
    CalendarCallback.filter((F.action == "IGNORE") & (F.purpose == "book")),
)
async def cb_cal_ignore(callback: CallbackQuery):
    await callback.answer("Эта дата недоступна")


# =====================================================================
# Шаг 2 — Выбор дня → время
# =====================================================================

@router.callback_query(
    CalendarCallback.filter((F.action == "DAY") & (F.purpose == "book")),
    UserBooking.select_date,
)
async def cb_select_day(callback: CallbackQuery, callback_data: CalendarCallback, state: FSMContext):
    sel = date(callback_data.year, callback_data.month, callback_data.day)
    date_str = sel.strftime("%d.%m.%Y")
    await state.update_data(selected_date=date_str, parsed_date=sel)

    times = await get_available_times(sel)
    if not times:
        await callback.answer(f"На {date_str} нет свободных слотов.", show_alert=True)
        return

    wd = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
    await callback.message.edit_text(
        f"💅 <b>Запись</b>\n\n📅 {date_str} ({wd[sel.weekday()]})\n\nВыберите время 👇",
        reply_markup=available_times_kb(times),
    )
    await state.set_state(UserBooking.select_time)
    await callback.answer()


# =====================================================================
# Назад к календарю
# =====================================================================

@router.callback_query(F.data == "book_back_to_calendar", UserBooking.select_time)
async def cb_back_to_calendar(callback: CallbackQuery, state: FSMContext):
    available = await get_available_dates_raw()
    if not available:
        await callback.message.edit_text(
            "Свободных слотов больше нет.",
            reply_markup=get_back_to_menu_keyboard(),
        )
        await state.clear()
        await callback.answer()
        return

    today = date.today()
    await callback.message.edit_text(
        "💅 <b>Запись на маникюр</b>\n\nВыберите дату 🟢",
        reply_markup=generate_calendar(
            today.year, today.month,
            purpose="book",
            available_dates=available,
            cancel_data="book_cancel",
        ),
    )
    await state.set_state(UserBooking.select_date)
    await callback.answer()


# =====================================================================
# Шаг 3 — Выбор времени → телефон
# =====================================================================

@router.callback_query(F.data.startswith("book_time:"), UserBooking.select_time)
async def cb_select_time(callback: CallbackQuery, state: FSMContext):
    """Сохраняет slot_id, просит номер телефона (Reply-клавиатура)."""
    slot_id = int(callback.data.split(":")[1])

    slot = await get_slot_by_id(slot_id)
    if slot is None or slot.is_booked:
        await callback.answer("❌ Слот уже занят!", show_alert=True)
        return

    data = await state.get_data()
    await state.update_data(slot_id=slot_id)

    date_str = data.get("selected_date", "")
    time_str = slot.time.strftime("%H:%M")

    # Удаляем inline и отправляем с Reply (для кнопки «Отправить номер»)
    try:
        await callback.message.delete()
    except Exception:
        pass

    await callback.message.answer(
        f"💅 <b>Запись</b>\n\n📅 {date_str}\n🕐 {time_str}\n\n"
        "📱 Отправьте номер телефона кнопкой ниже или введите вручную:",
        reply_markup=request_contact_kb(),
    )
    await state.set_state(UserBooking.enter_phone)
    await callback.answer()


# ------------------------------------------------------------------

@router.message(UserBooking.enter_phone, F.contact)
async def proc_phone_contact(message: Message, state: FSMContext):
    """Телефон через кнопку request_contact."""
    await _finish_phone(message, state, message.contact.phone_number)


@router.message(UserBooking.enter_phone, F.text)
async def proc_phone_text(message: Message, state: FSMContext):
    """Телефон введён вручную или «Отмена»."""
    if message.text.strip() == "❌ Отмена":
        await state.clear()
        await message.answer(
            "❌ Запись отменена.",
            reply_markup=get_main_menu_keyboard(message.from_user.id),
        )
        return

    phone = message.text.strip()
    if len("".join(c for c in phone if c.isdigit())) < 10:
        await message.answer(
            "❌ Некорректный номер.\nФормат: <code>+7XXXXXXXXXX</code>",
            reply_markup=request_contact_kb(),
        )
        return

    await _finish_phone(message, state, phone)


async def _finish_phone(message: Message, state: FSMContext, phone: str):
    """Сводка → подтверждение."""
    data = await state.get_data()
    slot_id = data.get("slot_id")
    date_str = data.get("selected_date", "")

    slot = await get_slot_by_id(slot_id)
    time_str = slot.time.strftime("%H:%M") if slot else "???"

    await state.update_data(phone=phone, time_str=time_str)

    await message.answer(
        f"📱 <b>Проверьте данные:</b>\n\n"
        f"📅 {date_str}\n🕐 {time_str}\n📱 <code>{phone}</code>\n\nВсё верно?",
        reply_markup=confirm_booking_kb(),
    )
    await state.set_state(UserBooking.confirm)


# =====================================================================
# Шаг 4 — Подтверждение
# =====================================================================

@router.callback_query(F.data == "book_confirm", UserBooking.confirm)
async def cb_confirm(callback: CallbackQuery, state: FSMContext, bot: Bot):
    """Создаёт запись, уведомляет клиента и админа."""
    data = await state.get_data()
    slot_id = data.get("slot_id")
    phone = data.get("phone", "")
    date_str = data.get("selected_date", "")
    time_str = data.get("time_str", "")
    username = callback.from_user.username

    result = await create_appointment(
        telegram_id=callback.from_user.id,
        slot_id=slot_id,
        phone=phone,
        username=username,
    )

    if result is None:
        await callback.message.edit_text(
            "❌ <b>Не удалось записаться.</b>\nСлот занят — попробуйте снова.",
            reply_markup=get_back_to_menu_keyboard(),
        )
        await state.clear()
        await callback.answer()
        return

    # Клиенту
    await callback.message.edit_text(
        f"✅ <b>Вы записаны!</b>\n\n📅 {date_str}\n🕐 {time_str}\n📱 <code>{phone}</code>\n\n"
        "💡 За 24 ч пришлём напоминание.\nОтменить → «👤 Мои записи».",
        reply_markup=get_back_to_menu_keyboard(),
    )

    # Админу
    try:
        uname = f"@{username}" if username else "—"
        fname = result.get("first_name", "")
        await bot.send_message(
            ADMIN_ID,
            f"🎉 <b>Новая запись!</b>\n\n👤 {fname} ({uname})\n📱 <code>{phone}</code>\n📅 {date_str}  🕐 {time_str}",
        )
    except Exception as exc:
        logger.warning("Не удалось уведомить админа: %s", exc)

    await state.clear()
    await callback.answer()
    logger.info("Запись #%s создана: uid=%s slot=%s", result["appointment_id"], callback.from_user.id, slot_id)


# =====================================================================
# Отмена бронирования
# =====================================================================

@router.callback_query(F.data == "book_cancel")
async def cb_book_cancel(callback: CallbackQuery, state: FSMContext):
    """Отмена на любом шаге FSM. Сбрасывает состояние + Reply-клавиатуру."""
    await state.clear()
    # Заменяем Reply-клавиатуру на inline-меню
    await callback.message.answer(
        "❌ Запись отменена.",
        reply_markup=get_main_menu_keyboard(callback.from_user.id),
    )
    await callback.answer("Отменено")


# =====================================================================
# 👤 Мои записи
# =====================================================================

@router.callback_query(F.data == "menu_my_appointments")
async def cb_my_appointments(callback: CallbackQuery, state: FSMContext):
    """Список активных записей (сбрасывает FSM на всякий случай)."""
    await state.clear()

    appointments = await get_user_appointments(callback.from_user.id)
    if not appointments:
        await callback.message.edit_text(
            "👤 <b>Мои записи</b>\n\nАктивных записей нет.\nНажмите 💅 «Записаться» в меню.",
            reply_markup=get_back_to_menu_keyboard(),
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        f"👤 <b>Мои записи</b> ({len(appointments)})",
        reply_markup=user_appointments_kb(appointments),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("my_appointment:"))
async def cb_appt_detail(callback: CallbackQuery):
    """Детали + кнопка отмены."""
    aid = int(callback.data.split(":")[1])
    appointments = await get_user_appointments(callback.from_user.id)
    target = next((a for a in appointments if a["id"] == aid), None)

    if target is None:
        await callback.answer("Запись не найдена.", show_alert=True)
        return

    sm = {"confirmed": "✅ Подтверждена", "pending": "⏳ Ожидает", "completed": "✅ Завершена"}

    await callback.message.edit_text(
        f"📋 <b>Детали записи</b>\n\n📅 {target['date']}\n🕐 {target['time']}\n"
        f"📊 {sm.get(target['status'], target['status'])}\n\nОтменить?",
        reply_markup=appointment_detail_kb(aid),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("cancel_appointment:"))
async def cb_cancel_user_appt(callback: CallbackQuery, bot: Bot):
    """Клиент отменяет свою запись."""
    aid = int(callback.data.split(":")[1])
    result = await cancel_appointment(aid)

    if result is None:
        await callback.answer("❌ Не удалось отменить.", show_alert=True)
        return

    await callback.message.edit_text(
        f"✅ <b>Запись отменена</b>\n\n📅 {result['date']}  🕐 {result['time']}\n\nСлот снова свободен.",
        reply_markup=get_back_to_menu_keyboard(),
    )

    try:
        await bot.send_message(
            ADMIN_ID,
            f"⚠️ <b>Клиент отменил запись</b>\n\n📅 {result['date']}  🕐 {result['time']}\n"
            f"👤 <code>{result['telegram_id']}</code>",
        )
    except Exception as exc:
        logger.warning("Не удалось уведомить админа об отмене: %s", exc)

    await callback.answer("Отменено")
    logger.info("Клиент %s отменил запись #%s", callback.from_user.id, aid)

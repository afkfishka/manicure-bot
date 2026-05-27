"""
handlers/admin.py — Хендлеры админ-панели.

Все хендлеры защищены проверкой ``is_admin(user_id)``.
Структура: главное меню → 4 подменю (Расписание, Записи, Портфолио, Контент).
"""

import logging
import re
from datetime import date, datetime, time, timedelta

from aiogram import F, Bot, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InputMediaPhoto, Message

from core.config import ADMIN_ID
from database.requests import (
    add_portfolio_photo,
    add_slots,
    cancel_appointment,
    delete_portfolio_photo,
    delete_slot,
    get_all_slots_for_date,
    get_all_upcoming_appointments,
    get_contacts,
    get_dates_with_slots,
    get_portfolio_count,
    get_portfolio_photos,
    get_price,
    update_contacts,
    update_price,
)
from keyboards.calendar import CalendarCallback, generate_calendar
from keyboards.inline import (
    admin_appointments_kb,
    admin_appointments_submenu_kb,
    admin_content_kb,
    admin_main_kb,
    admin_portfolio_kb,
    admin_portfolio_manage_kb,
    admin_schedule_kb,
    admin_slots_for_date_kb,
    cancel_fsm_kb,
    confirm_cancel_appt_kb,
    get_main_menu_keyboard,
    get_portfolio_keyboard,
)
from utils.states import AdminStates

router = Router()
logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# Хелпер авторизации
# ------------------------------------------------------------------

def is_admin(user_id: int) -> bool:
    """Проверяет соответствие ``user_id`` значению из ``.env``."""
    return user_id == ADMIN_ID


# ====================================================================
# Главное меню админ-панели
# ====================================================================

@router.callback_query(F.data == "menu_admin")
async def cb_admin_panel(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Доступ запрещён", show_alert=True)
        return
    await callback.message.edit_text(
        "⚙️ <b>Админ-панель</b>\n\nВыберите раздел:",
        reply_markup=admin_main_kb(),
    )
    await callback.answer()


# ====================================================================
# Подменю: Расписание
# ====================================================================

@router.callback_query(F.data == "admin_submenu_schedule")
async def cb_schedule_submenu(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    await callback.message.edit_text(
        "📅 <b>Расписание</b>", reply_markup=admin_schedule_kb(),
    )
    await callback.answer()


# ====================================================================
# Подменю: Записи клиентов
# ====================================================================

@router.callback_query(F.data == "admin_submenu_appointments")
async def cb_appointments_submenu(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    await callback.message.edit_text(
        "📋 <b>Записи клиентов</b>", reply_markup=admin_appointments_submenu_kb(),
    )
    await callback.answer()


# ====================================================================
# Подменю: Портфолио
# ====================================================================

@router.callback_query(F.data == "admin_submenu_portfolio")
async def cb_portfolio_submenu(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    count = await get_portfolio_count()
    await callback.message.edit_text(
        f"📸 <b>Портфолио</b> ({count} фото)", reply_markup=admin_portfolio_kb(count),
    )
    await callback.answer()


# ====================================================================
# Подменю: Контент
# ====================================================================

@router.callback_query(F.data == "admin_submenu_content")
async def cb_content_submenu(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    await callback.message.edit_text(
        "📝 <b>Контент</b>", reply_markup=admin_content_kb(),
    )
    await callback.answer()


# ====================================================================
# FSM: Прайс
# ====================================================================

@router.callback_query(F.data == "admin_edit_price")
async def cb_edit_price(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    current = await get_price()
    await callback.message.edit_text(
        f"📝 <b>Прайс</b>\n\n<b>Сейчас:</b>\n{current}\n\n"
        "👇 Отправьте новый текст (HTML: &lt;b&gt;, &lt;i&gt;):",
        reply_markup=cancel_fsm_kb(),
    )
    await state.set_state(AdminStates.editing_price)
    await callback.answer()


@router.message(AdminStates.editing_price, F.text)
async def proc_edit_price(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    text = message.text.strip()
    if len(text) < 3:
        await message.answer("❌ Слишком короткий.", reply_markup=cancel_fsm_kb())
        return
    await update_price(text)
    logger.info("Прайс обновлён админом %s", message.from_user.id)
    await message.answer("✅ <b>Прайс обновлён!</b>", reply_markup=admin_content_kb())
    await state.clear()


# ====================================================================
# FSM: Контакты
# ====================================================================

@router.callback_query(F.data == "admin_edit_contacts")
async def cb_edit_contacts(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    current = await get_contacts()
    await callback.message.edit_text(
        f"📞 <b>Контакты</b>\n\n<b>Сейчас:</b>\n{current}\n\n"
        "👇 Отправьте новый текст:",
        reply_markup=cancel_fsm_kb(),
    )
    await state.set_state(AdminStates.editing_contacts)
    await callback.answer()


@router.message(AdminStates.editing_contacts, F.text)
async def proc_edit_contacts(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    text = message.text.strip()
    if len(text) < 3:
        await message.answer("❌ Слишком короткий.", reply_markup=cancel_fsm_kb())
        return
    await update_contacts(text)
    logger.info("Контакты обновлены админом %s", message.from_user.id)
    await message.answer("✅ <b>Контакты обновлены!</b>", reply_markup=admin_content_kb())
    await state.clear()


# ====================================================================
# FSM: Добавление фото
# ====================================================================

@router.callback_query(F.data == "admin_add_photo")
async def cb_add_photo(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    await callback.message.edit_text(
        "📸 <b>Добавить фото</b>\n\nОтправьте фотографию:",
        reply_markup=cancel_fsm_kb(),
    )
    await state.set_state(AdminStates.adding_portfolio_photo)
    await callback.answer()


@router.message(AdminStates.adding_portfolio_photo, F.photo)
async def proc_add_photo(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await state.clear()
        return
    file_id = message.photo[-1].file_id
    pid = await add_portfolio_photo(file_id, caption=message.caption)
    total = await get_portfolio_count()
    logger.info("Фото %s добавлено в портфолио (всего %d)", pid, total)
    await message.answer(
        f"✅ Фото добавлено! (ID {pid}, всего {total})",
        reply_markup=admin_portfolio_kb(total),
    )
    await state.clear()


@router.message(AdminStates.adding_portfolio_photo)
async def proc_add_photo_invalid(message: Message):
    await message.answer("❌ Пришлите именно <b>фото</b>.", reply_markup=cancel_fsm_kb())


# ====================================================================
# Управление портфолио
# ====================================================================

@router.callback_query(F.data == "admin_manage_portfolio")
async def cb_manage_portfolio(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    count = await get_portfolio_count()
    await callback.message.edit_text(
        f"📸 <b>Управление</b> ({count} фото)",
        reply_markup=admin_portfolio_manage_kb(count),
    )
    await callback.answer()


@router.callback_query(F.data == "admin_view_portfolio")
async def cb_view_portfolio(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    photos = await get_portfolio_photos()
    if not photos:
        await callback.message.edit_text(
            "📸 Пусто.", reply_markup=admin_portfolio_manage_kb(0),
        )
        await callback.answer()
        return
    kb = get_portfolio_keyboard(0, len(photos), is_admin=True)
    await callback.message.answer_photo(
        photos[0].file_id,
        caption=f"📸 1 / {len(photos)}",
        reply_markup=kb,
    )
    try:
        await callback.message.delete()
    except Exception:
        pass
    await callback.answer()


@router.callback_query(F.data.startswith("admin_delete_photo:"))
async def cb_delete_photo(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    idx = int(callback.data.split(":")[1])
    photos = await get_portfolio_photos()
    if not photos or idx >= len(photos):
        return await callback.answer("Не найдено", show_alert=True)

    await delete_portfolio_photo(photos[idx].id)
    logger.info("Фото портфолио #%d удалено", photos[idx].id)
    await callback.answer("✅ Удалено")

    photos = await get_portfolio_photos()
    if not photos:
        await callback.message.edit_caption("📸 Пусто.")
        await callback.message.answer("📸 Все фото удалены.", reply_markup=admin_portfolio_manage_kb(0))
        return

    ni = min(idx, len(photos) - 1)
    await callback.message.edit_media(
        InputMediaPhoto(media=photos[ni].file_id, caption=f"📸 {ni+1} / {len(photos)}"),
        reply_markup=get_portfolio_keyboard(ni, len(photos), is_admin=True),
    )


# ====================================================================
# Перелистывание портфолио (общий)
# ====================================================================

@router.callback_query(F.data.startswith("portfolio:"))
async def cb_portfolio_page(callback: CallbackQuery):
    idx = int(callback.data.split(":")[1])
    photos = await get_portfolio_photos()
    if not photos or not (0 <= idx < len(photos)):
        return await callback.answer("Не найдено", show_alert=True)

    admin = is_admin(callback.from_user.id)
    await callback.message.edit_media(
        InputMediaPhoto(media=photos[idx].file_id, caption=f"📸 {idx+1} / {len(photos)}"),
        reply_markup=get_portfolio_keyboard(idx, len(photos), is_admin=admin),
    )
    await callback.answer()


# ====================================================================
# FSM: Создание слотов (календарь)
# ====================================================================

def _future_dates(days: int = 180) -> list[date]:
    """Все даты от сегодня до ``days`` вперёд."""
    t = date.today()
    return [t + timedelta(days=i) for i in range(days)]


@router.callback_query(F.data == "admin_manage_slots")
async def cb_create_slots(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    t = date.today()
    await callback.message.edit_text(
        "🗓 <b>Создание слотов</b>\n\nШаг 1 — выберите дату (🟢 кликабельны):",
        reply_markup=generate_calendar(
            t.year, t.month, "admin_add", _future_dates(), "admin_cancel_fsm",
        ),
    )
    await state.set_state(AdminStates.select_date)
    await callback.answer()


@router.callback_query(
    CalendarCallback.filter((F.action == "PREV") & (F.purpose == "admin_add")),
    AdminStates.select_date,
)
async def cb_add_cal_prev(callback: CallbackQuery, cd: CalendarCallback):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    await callback.message.edit_reply_markup(
        reply_markup=generate_calendar(
            cd.year, cd.month, "admin_add", _future_dates(), "admin_cancel_fsm",
        ),
    )
    await callback.answer()


@router.callback_query(
    CalendarCallback.filter((F.action == "NEXT") & (F.purpose == "admin_add")),
    AdminStates.select_date,
)
async def cb_add_cal_next(callback: CallbackQuery, cd: CalendarCallback):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    await callback.message.edit_reply_markup(
        reply_markup=generate_calendar(
            cd.year, cd.month, "admin_add", _future_dates(), "admin_cancel_fsm",
        ),
    )
    await callback.answer()


@router.callback_query(
    CalendarCallback.filter((F.action == "DAY") & (F.purpose == "admin_add")),
    AdminStates.select_date,
)
async def cb_add_cal_day(callback: CallbackQuery, cd: CalendarCallback, state: FSMContext):
    """Дата выбрана → просим ввести время."""
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    sel = date(cd.year, cd.month, cd.day)
    await state.update_data(slot_date=sel)
    await callback.message.edit_text(
        f"🗓 <b>Создание слотов</b>\n\n✅ Дата: <b>{sel.strftime('%d.%m.%Y')}</b>\n\n"
        "Шаг 2 — введите время через запятую:\n<code>10:00, 12:00, 15:30</code>",
        reply_markup=cancel_fsm_kb(),
    )
    await state.set_state(AdminStates.enter_times)
    await callback.answer()


@router.message(AdminStates.enter_times, F.text)
async def proc_slot_times(message: Message, state: FSMContext):
    """Парсинг времени, валидация, создание слотов."""
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    data = await state.get_data()
    slot_date: date = data.get("slot_date")
    if slot_date is None:
        await state.clear()
        await message.answer("❌ Ошибка состояния. Начните заново.", reply_markup=admin_schedule_kb())
        return

    raw_times = message.text.strip().split(",")
    parsed: list[time] = []
    errors: list[str] = []

    for raw in raw_times:
        raw = raw.strip()
        if not raw:
            continue
        try:
            parsed.append(datetime.strptime(raw, "%H:%M").time())
        except ValueError:
            errors.append(raw)

    if errors:
        await message.answer(
            f"❌ Неверный формат: <b>{', '.join(errors)}</b>\n\n"
            f"Формат: <code>ЧЧ:ММ</code> через запятую.",
            reply_markup=cancel_fsm_kb(),
        )
        return

    if not parsed:
        await message.answer("❌ Нет корректного времени.", reply_markup=cancel_fsm_kb())
        return

    added = await add_slots(slot_date, parsed)
    ds = slot_date.strftime("%d.%m.%Y")
    ts = ", ".join(t.strftime("%H:%M") for t in parsed)
    logger.info("Слоты добавлены: %s %s (+%d)", ds, ts, added)

    await message.answer(
        f"✅ <b>Слоты добавлены!</b>\n\n📅 {ds}\n🕐 {ts}\n➕ {added} новых, "
        f"⏭ {len(parsed) - added} дублей",
        reply_markup=admin_schedule_kb(),
    )
    await state.clear()


# ====================================================================
# Календарь: удаление слотов (без FSM)
# ====================================================================

@router.callback_query(F.data == "admin_delete_slots")
async def cb_delete_slots(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    dates = await get_dates_with_slots()
    t = date.today()
    await callback.message.edit_text(
        "🗑 <b>Удаление слотов</b>\n\n🟢 — даты со слотами",
        reply_markup=generate_calendar(t.year, t.month, "admin_del", dates, "menu_admin"),
    )
    await callback.answer()


@router.callback_query(CalendarCallback.filter((F.action == "PREV") & (F.purpose == "admin_del")))
async def cb_del_cal_prev(callback: CallbackQuery, cd: CalendarCallback):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    dates = await get_dates_with_slots()
    await callback.message.edit_reply_markup(
        reply_markup=generate_calendar(cd.year, cd.month, "admin_del", dates, "menu_admin"),
    )
    await callback.answer()


@router.callback_query(CalendarCallback.filter((F.action == "NEXT") & (F.purpose == "admin_del")))
async def cb_del_cal_next(callback: CallbackQuery, cd: CalendarCallback):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    dates = await get_dates_with_slots()
    await callback.message.edit_reply_markup(
        reply_markup=generate_calendar(cd.year, cd.month, "admin_del", dates, "menu_admin"),
    )
    await callback.answer()


@router.callback_query(CalendarCallback.filter((F.action == "DAY") & (F.purpose == "admin_del")))
async def cb_del_cal_day(callback: CallbackQuery, cd: CalendarCallback):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    sel = date(cd.year, cd.month, cd.day)
    ds = sel.strftime("%d.%m.%Y")
    slots = await get_all_slots_for_date(sel)
    free = sum(1 for s in slots if not s["is_booked"])
    booked = len(slots) - free
    await callback.message.edit_text(
        f"🗑 <b>{ds}</b>\n\n🟢 Свободных: {free}\n🔒 Занятых: {booked}",
        reply_markup=admin_slots_for_date_kb(slots),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_del_slot:"))
async def cb_del_slot(callback: CallbackQuery):
    """Удаляет свободный слот и обновляет список на эту же дату."""
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    sid = int(callback.data.split(":")[1])
    ok = await delete_slot(sid)
    if not ok:
        return await callback.answer("Занят или не найден", show_alert=True)

    logger.info("Слот #%d удалён", sid)
    await callback.answer("✅ Удалён")

    # Определяем дату из текста сообщения
    text = callback.message.text or ""
    m = re.search(r"(\d{2}\.\d{2}\.\d{4})", text)
    if not m:
        return await callback.message.edit_text("✅ Удалено.", reply_markup=admin_main_kb())

    pd = datetime.strptime(m.group(1), "%d.%m.%Y").date()
    slots = await get_all_slots_for_date(pd)
    if not slots:
        dates = await get_dates_with_slots()
        t = date.today()
        return await callback.message.edit_text(
            "🗑 Все слоты удалены.",
            reply_markup=generate_calendar(t.year, t.month, "admin_del", dates, "menu_admin"),
        )

    free = sum(1 for s in slots if not s["is_booked"])
    booked = len(slots) - free
    await callback.message.edit_text(
        f"🗑 <b>{pd.strftime('%d.%m.%Y')}</b>\n\n🟢 {free}  🔒 {booked}",
        reply_markup=admin_slots_for_date_kb(slots),
    )


@router.callback_query(F.data == "ignore")
async def cb_ignore(callback: CallbackQuery):
    await callback.answer("Недоступно")


# ====================================================================
# Управление записями клиентов
# ====================================================================

@router.callback_query(F.data == "admin_appointments")
async def cb_appointments(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    appts = await get_all_upcoming_appointments()
    if not appts:
        await callback.message.edit_text(
            "📋 Записей нет.", reply_markup=admin_appointments_submenu_kb(),
        )
        await callback.answer()
        return

    lines = []
    for i, a in enumerate(appts, 1):
        n = a["first_name"] or a["username"] or "Клиент"
        lines.append(f'{i}. 👤 <b>{n}</b> — {a["date"]} {a["time"]}\n   📱 <code>{a["phone"]}</code>')
    await callback.message.edit_text(
        "📋 <b>Записи</b>\n\n" + "\n".join(lines),
        reply_markup=admin_appointments_kb(appts),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_appt:"))
async def cb_appt_detail(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    aid = int(callback.data.split(":")[1])
    appts = await get_all_upcoming_appointments()
    t = next((a for a in appts if a["id"] == aid), None)
    if t is None:
        return await callback.answer("Не найдена", show_alert=True)

    n = t["first_name"] or t["username"] or "Клиент"
    await callback.message.edit_text(
        f"📋 <b>Запись</b>\n\n👤 {n}\n📱 <code>{t['phone']}</code>\n"
        f"📅 {t['date']}  🕐 {t['time']}\n\nОтменить?",
        reply_markup=confirm_cancel_appt_kb(aid),
    )
    await callback.answer()


@router.callback_query(F.data.startswith("admin_cancel_appt:"))
async def cb_cancel_appt(callback: CallbackQuery, bot: Bot):
    """Админ отменяет запись + уведомление клиенту."""
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)
    aid = int(callback.data.split(":")[1])

    # Получаем данные до отмены
    appts = await get_all_upcoming_appointments()
    target = next((a for a in appts if a["id"] == aid), None)
    if target is None:
        return await callback.answer("Не найдена или уже отменена", show_alert=True)

    cid = target["telegram_id"]
    cname = target["first_name"] or target["username"] or "Клиент"
    ad, at = target["date"], target["time"]

    result = await cancel_appointment(aid)
    if result is None:
        return await callback.answer("Ошибка отмены", show_alert=True)

    logger.info("Админ отменил запись #%d", aid)

    await callback.message.edit_text(
        f"✅ <b>Отменено</b>\n\n👤 {cname}\n📅 {ad}  🕐 {at}\n\nКлиент уведомлён.",
        reply_markup=admin_appointments_submenu_kb(),
    )
    await callback.answer("✅")

    try:
        await bot.send_message(
            cid,
            f"⚠️ <b>Ваша запись отменена мастером</b>\n\n📅 {ad}  🕐 {at}\n\n"
            "Для перезаписи — 💅 «Записаться» в меню.",
        )
    except Exception as exc:
        logger.warning("Не удалось уведомить клиента %s: %s", cid, exc)


# ====================================================================
# Отмена FSM (глобальная для админа)
# ====================================================================

@router.callback_query(F.data == "admin_cancel_fsm", StateFilter("*"))
async def cb_cancel_fsm(callback: CallbackQuery, state: FSMContext):
    """Сброс любого FSM-состояния → возврат в админ-панель."""
    if not is_admin(callback.from_user.id):
        return await callback.answer("❌", show_alert=True)

    st = await state.get_state()
    await state.clear()
    label = "Действие отменено.\n\n" if st else ""
    await callback.message.edit_text(
        f"{label}⚙️ <b>Админ-панель</b>", reply_markup=admin_main_kb(),
    )
    await callback.answer("Отменено" if st else "")

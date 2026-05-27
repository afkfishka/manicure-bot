"""
database/requests.py — Асинхронные CRUD-функции.

Каждая функция открывает свою сессию через ``async with`` —
гарантированный commit/rollback.  Возвращает plain-dict, а не ORM-объект,
чтобы данные были доступны после закрытия сессии.
"""

import logging
from datetime import date, datetime, time, timedelta
from typing import Optional

from sqlalchemy import and_, delete, distinct, select
from sqlalchemy.orm import selectinload

from database.db import async_session_factory
from database.models import (
    Appointment,
    AppointmentStatus,
    Contacts,
    Portfolio,
    Price,
    Slot,
    User,
)

logger = logging.getLogger(__name__)


# =====================================================================
# Price
# =====================================================================

async def get_price() -> str:
    """Текст прайса (создаёт дефолтную строку при отсутствии)."""
    async with async_session_factory() as session:
        row = (await session.execute(select(Price))).scalar_one_or_none()
        if row is None:
            row = Price(text="💰 Прайс-лист пока не заполнен.")
            session.add(row)
            await session.commit()
        return row.text


async def update_price(new_text: str) -> None:
    """Полная замена текста прайса."""
    async with async_session_factory() as session:
        row = (await session.execute(select(Price))).scalar_one_or_none()
        if row is None:
            session.add(Price(text=new_text))
        else:
            row.text = new_text
        await session.commit()
        logger.info("Прайс обновлён")


# =====================================================================
# Contacts
# =====================================================================

async def get_contacts() -> str:
    """Текст контактов (создаёт дефолт при отсутствии)."""
    async with async_session_factory() as session:
        row = (await session.execute(select(Contacts))).scalar_one_or_none()
        if row is None:
            row = Contacts(
                text="📱 Телефон: +7 (XXX) XXX-XX-XX\n"
                     "📍 Адрес: г. Город, ул. Улица, д. 1\n"
                     "⏰ Время работы: 09:00 – 21:00\n\n"
                     "💬 Написать: @your_username"
            )
            session.add(row)
            await session.commit()
        return row.text


async def update_contacts(new_text: str) -> None:
    """Полная замена текста контактов."""
    async with async_session_factory() as session:
        row = (await session.execute(select(Contacts))).scalar_one_or_none()
        if row is None:
            session.add(Contacts(text=new_text))
        else:
            row.text = new_text
        await session.commit()
        logger.info("Контакты обновлены")


# =====================================================================
# Portfolio
# =====================================================================

async def add_portfolio_photo(file_id: str, caption: str | None = None) -> int:
    """Добавляет фото; возвращает id записи."""
    async with async_session_factory() as session:
        p = Portfolio(file_id=file_id, caption=caption)
        session.add(p)
        await session.commit()
        await session.refresh(p)
        return p.id


async def get_portfolio_photos() -> list[Portfolio]:
    """Все фото портфолио (ASC по дате)."""
    async with async_session_factory() as session:
        return list((
            await session.execute(select(Portfolio).order_by(Portfolio.added_at.asc()))
        ).scalars().all())


async def get_portfolio_count() -> int:
    """Количество фото."""
    async with async_session_factory() as s:
        from sqlalchemy import func
        return (await s.execute(select(func.count(Portfolio.id))).scalar()) or 0


async def delete_portfolio_photo(photo_id: int) -> bool:
    """Удаляет фото по id. ``False`` если не найдено."""
    async with async_session_factory() as session:
        p = (await session.execute(select(Portfolio).where(Portfolio.id == photo_id))).scalar_one_or_none()
        if p is None:
            return False
        await session.delete(p)
        await session.commit()
        return True


# =====================================================================
# Slots
# =====================================================================

async def add_slots(slot_date: date, times_list: list[time]) -> int:
    """
    Массовое добавление слотов на дату. Пропускает дубли.

    Returns:
        Количество реально добавленных строк.
    """
    added = 0
    async with async_session_factory() as session:
        for t in times_list:
            exists = await session.execute(
                select(Slot).where(and_(Slot.date == slot_date, Slot.time == t))
            )
            if exists.scalar_one_or_none() is not None:
                continue
            session.add(Slot(date=slot_date, time=t, is_booked=False))
            added += 1
        await session.commit()
    logger.info("add_slots(%s): +%d", slot_date, added)
    return added


async def get_available_dates_raw() -> list[date]:
    """Даты со свободными слотами (>= сегодня)."""
    async with async_session_factory() as s:
        rows = await s.execute(
            select(distinct(Slot.date))
            .where(and_(Slot.date >= date.today(), Slot.is_booked.is_(False)))
            .order_by(Slot.date)
        )
        return list(rows.scalars().all())


async def get_dates_with_slots() -> list[date]:
    """Все даты, где есть любые слоты (админ-календарь)."""
    async with async_session_factory() as s:
        rows = await s.execute(
            select(distinct(Slot.date))
            .where(Slot.date >= date.today())
            .order_by(Slot.date)
        )
        return list(rows.scalars().all())


async def get_available_times(target_date: date) -> list[dict]:
    """Свободные слоты на дату ``[{'id','time'}, …]``."""
    async with async_session_factory() as s:
        rows = await s.execute(
            select(Slot)
            .where(and_(Slot.date == target_date, Slot.is_booked.is_(False)))
            .order_by(Slot.time)
        )
        return [{"id": r.id, "time": r.time.strftime("%H:%M")} for r in rows.scalars().all()]


async def get_all_slots_for_date(target_date: date) -> list[dict]:
    """Все слоты (свободные + занятые) на дату (админ)."""
    async with async_session_factory() as s:
        rows = await s.execute(
            select(Slot).where(Slot.date == target_date).order_by(Slot.time)
        )
        return [
            {"id": r.id, "time": r.time.strftime("%H:%M"), "is_booked": r.is_booked}
            for r in rows.scalars().all()
        ]


async def get_slot_by_id(slot_id: int) -> Optional[Slot]:
    """ORM-объект слота. Использовать только внутри сессии или для чтения скаляров."""
    async with async_session_factory() as s:
        return (await s.execute(select(Slot).where(Slot.id == slot_id))).scalar_one_or_none()


async def delete_slot(slot_id: int) -> bool:
    """
    Удаляет свободный слот.
    Также чистит отменённые записи, ссылающиеся на него (FK NOT NULL).
    """
    async with async_session_factory() as s:
        slot = (await s.execute(select(Slot).where(Slot.id == slot_id))).scalar_one_or_none()
        if slot is None or slot.is_booked:
            return False
        # Чистим отменённые записи с этим slot_id
        await s.execute(
            delete(Appointment).where(
                and_(Appointment.slot_id == slot_id, Appointment.status == AppointmentStatus.CANCELLED)
            )
        )
        await s.delete(slot)
        await s.commit()
        logger.info("Слот #%d удалён", slot_id)
        return True


# =====================================================================
# Appointments
# =====================================================================

async def create_appointment(
    telegram_id: int, slot_id: int, phone: str, username: str | None = None
) -> Optional[dict]:
    """
    Атомарное создание записи: помечает слот is_booked, сохраняет телефон, создаёт Appointment.

    Returns:
        dict с данными для уведомлений или ``None`` при ошибке.
    """
    async with async_session_factory() as s:
        slot = (await s.execute(select(Slot).where(Slot.id == slot_id))).scalar_one_or_none()
        if slot is None or slot.is_booked:
            return None

        user = (await s.execute(select(User).where(User.telegram_id == telegram_id))).scalar_one_or_none()
        if user is None:
            user = User(telegram_id=telegram_id, username=username)
            s.add(user)
            await s.flush()

        user.phone = phone
        slot.is_booked = True
        appt = Appointment(user_id=user.id, slot_id=slot_id, status=AppointmentStatus.CONFIRMED)
        s.add(appt)
        await s.commit()
        logger.info("Запись #%d: uid=%s slot=%s", appt.id, telegram_id, slot_id)
        return {
            "appointment_id": appt.id,
            "date": slot.date.strftime("%d.%m.%Y"),
            "time": slot.time.strftime("%H:%M"),
            "username": username or "—",
            "phone": phone,
            "first_name": user.first_name or "",
        }


async def get_user_appointments(telegram_id: int) -> list[dict]:
    """Активные (не отменённые) записи пользователя."""
    async with async_session_factory() as s:
        user = (await s.execute(select(User).where(User.telegram_id == telegram_id))).scalar_one_or_none()
        if user is None:
            return []
        rows = await s.execute(
            select(Appointment, Slot)
            .join(Slot, Appointment.slot_id == Slot.id)
            .where(and_(Appointment.user_id == user.id, Appointment.status != AppointmentStatus.CANCELLED))
            .order_by(Slot.date, Slot.time)
        )
        return [
            {"id": a.id, "date": sl.date.strftime("%d.%m.%Y"), "time": sl.time.strftime("%H:%M"), "status": a.status.value}
            for a, sl in rows.all()
        ]


async def cancel_appointment(appointment_id: int) -> Optional[dict]:
    """Отмена записи + освобождение слота. Возвращает данные для уведомления."""
    async with async_session_factory() as s:
        appt = (
            await s.execute(
                select(Appointment)
                .where(Appointment.id == appointment_id)
                .options(selectinload(Appointment.slot), selectinload(Appointment.user))
            )
        ).scalar_one_or_none()
        if appt is None or appt.status == AppointmentStatus.CANCELLED:
            return None

        appt.status = AppointmentStatus.CANCELLED
        slot = (await s.execute(select(Slot).where(Slot.id == appt.slot_id)).scalars()).first()
        if slot:
            slot.is_booked = False
        await s.commit()
        logger.info("Запись #%d отменена", appointment_id)
        return {
            "telegram_id": appt.user.telegram_id,
            "date": slot.date.strftime("%d.%m.%Y") if slot else "?",
            "time": slot.time.strftime("%H:%M") if slot else "?",
        }


async def get_all_upcoming_appointments() -> list[dict]:
    """Все будущие подтверждённые записи (для админа)."""
    async with async_session_factory() as s:
        rows = await s.execute(
            select(Appointment, Slot, User)
            .join(Slot, Appointment.slot_id == Slot.id)
            .join(User, Appointment.user_id == User.id)
            .where(and_(Appointment.status == AppointmentStatus.CONFIRMED, Slot.date >= date.today()))
            .order_by(Slot.date, Slot.time)
        )
        return [
            {
                "id": a.id,
                "telegram_id": u.telegram_id,
                "first_name": u.first_name or "",
                "username": u.username or "",
                "phone": u.phone or "",
                "date": sl.date.strftime("%d.%m.%Y"),
                "time": sl.time.strftime("%H:%M"),
            }
            for a, sl, u in rows.all()
        ]


# =====================================================================
# Напоминания
# =====================================================================

async def get_appointments_for_reminder() -> list[dict]:
    """
    Записи за 20–28 ч до слота, ``reminder_sent=False``.
    Помечает ``reminder_sent=True`` и возвращает данные.
    """
    now = datetime.now()
    lo, hi = now + timedelta(hours=20), now + timedelta(hours=28)

    async with async_session_factory() as s:
        rows = await s.execute(
            select(Appointment, Slot, User)
            .join(Slot, Appointment.slot_id == Slot.id)
            .join(User, Appointment.user_id == User.id)
            .where(and_(Appointment.status == AppointmentStatus.CONFIRMED, Appointment.reminder_sent.is_(False)))
        )
        hit = [(a, sl, u) for a, sl, u in rows.all() if lo <= datetime.combine(sl.date, sl.time) <= hi]

        for a, _, _ in hit:
            a.reminder_sent = True
        await s.commit()

        return [
            {"telegram_id": u.telegram_id, "date": sl.date.strftime("%d.%m.%Y"),
             "time": sl.time.strftime("%H:%M"), "first_name": u.first_name or ""}
            for _, sl, u in hit
        ]

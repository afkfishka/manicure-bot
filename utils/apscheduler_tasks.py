"""
utils/apscheduler_tasks.py — Фоновые задачи по расписанию (APScheduler).

Задачи:
  - send_reminders: напоминания клиентам за ~24 часа до записи
"""

import logging

from aiogram import Bot

from database.requests import get_appointments_for_reminder

logger = logging.getLogger(__name__)


async def send_reminders(bot: Bot) -> None:
    """
    Рассылает напоминания клиентам за 20–28 часов до записи.

    Вызывается APScheduler'ом каждые 60 минут.
    Алгоритм:
      1. Получает записи, до которых 20–28 часов (reminder_sent=False)
      2. Помечает их reminder_sent=True в БД
      3. Рассылает уведомления клиентам
    """
    try:
        appointments = await get_appointments_for_reminder()
    except Exception as e:
        logger.error(f"❌ Ошибка при получении записей для напоминаний: {e}")
        return

    if not appointments:
        return

    logger.info(f"🔔 Отправка напоминаний: {len(appointments)} клиентам")

    for appt in appointments:
        try:
            name = f", {appt['first_name']}" if appt["first_name"] else ""
            await bot.send_message(
                chat_id=appt["telegram_id"],
                text=(
                    f"🔔 <b>Напоминание!</b>\n\n"
                    f"Привет{name}! ✨\n"
                    f"Завтра жду вас на маникюр:\n\n"
                    f"📅 Дата: <b>{appt['date']}</b>\n"
                    f"🕐 Время: <b>{appt['time']}</b>\n\n"
                    f"Если планы изменились, пожалуйста, свяжитесь со мной. 📞"
                ),
            )
            logger.info(
                f"  ✅ Напоминание отправлено: {appt['telegram_id']} "
                f"({appt['date']} {appt['time']})"
            )
        except Exception as e:
            # Клиент мог заблокировать бота
            logger.warning(
                f"  ⚠️ Не удалось отправить напоминание {appt['telegram_id']}: {e}"
            )

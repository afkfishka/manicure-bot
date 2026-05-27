"""
main.py — Точка входа в приложение.

Ответственности:
  - Настройка логирования (файл + консоль)
  - Инициализация БД, Bot, Dispatcher
  - Подключение роутеров (порядок важен!)
  - Запуск APScheduler (напоминания)
  - Graceful shutdown

Запуск: ``python main.py``
"""

import asyncio
import logging
import sys
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from core.config import BOT_TOKEN
from database.db import create_tables
from handlers.admin import router as admin_router
from handlers.booking import router as booking_router
from handlers.errors import router as error_router
from handlers.user import router as user_router
from utils.apscheduler_tasks import send_reminders

# ---------------------------------------------------------------------------
# Логирование: консоль (INFO+) + файл (DEBUG+)
# ---------------------------------------------------------------------------
LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)

_formatter = logging.Formatter(
    "[%(asctime)s] %(levelname)s - %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

_console_handler = logging.StreamHandler(sys.stdout)
_console_handler.setLevel(logging.INFO)
_console_handler.setFormatter(_formatter)

_file_handler = logging.FileHandler(LOG_DIR / "bot.log", encoding="utf-8")
_file_handler.setLevel(logging.DEBUG)
_file_handler.setFormatter(_formatter)

logging.basicConfig(
    level=logging.DEBUG,
    handlers=[_console_handler, _file_handler],
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Async entry-point
# ---------------------------------------------------------------------------

async def main() -> None:
    """Инициализация всех компонентов и запуск long-polling."""

    # 1. БД
    await create_tables()
    logger.info("БД: таблицы созданы / проверены")

    # 2. Bot & Dispatcher
    bot = Bot(
        token=BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()

    # 3. Роутеры (порядок: admin → booking → user → errors-последним)
    dp.include_router(admin_router)
    dp.include_router(booking_router)
    dp.include_router(user_router)
    dp.include_router(error_router)

    # 4. APScheduler — напоминания каждый час
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        send_reminders,
        trigger="interval",
        minutes=60,
        kwargs={"bot": bot},
        id="send_reminders",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("APScheduler запущен — напоминания каждые 60 мин")

    # 5. Сброс вебхука / pending-обновлений
    await bot.delete_webhook(drop_pending_updates=True)
    logger.info("Вебхук удалён, pending-обновления сброшены")

    # 6. Polling
    logger.info("Бот запущен")
    try:
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()
        logger.info("Бот остановлен")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Процесс прерван пользователем")

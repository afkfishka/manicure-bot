"""
core/config.py — Центральная конфигурация проекта.
Все чувствительные данные читаются из .env файла.
"""

import os
from dotenv import load_dotenv

# Загружаем переменные окружения из .env
load_dotenv()


# ===== Telegram =====
BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
if not BOT_TOKEN:
    raise ValueError("❌ BOT_TOKEN не задан в .env файле!")

ADMIN_ID: int = int(os.getenv("ADMIN_ID", "0"))
if ADMIN_ID == 0:
    raise ValueError("❌ ADMIN_ID не задан в .env файле!")

# Канал подписки (если пусто — проверка подписки отключена)
CHANNEL_ID: str = os.getenv("CHANNEL_ID", "")
CHANNEL_LINK: str = os.getenv("CHANNEL_LINK", "")


# ===== База данных =====
# Используем aiosqlite для асинхронной работы с SQLite
DATABASE_URL: str = "sqlite+aiosqlite:///bot_database.db"

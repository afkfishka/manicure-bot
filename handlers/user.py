"""
handlers/user.py — Базовые пользовательские хендлеры.

Роутер: /start, подписка, прайс, портфолио, контакты, back_to_menu.
Бронирование → booking.py, админ-панель → admin.py.
"""

import logging

from aiogram import Router, F, Bot
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from core.config import ADMIN_ID, CHANNEL_ID
from database.db import async_session_factory
from database.models import User
from database.requests import get_contacts, get_portfolio_photos, get_price
from keyboards.inline import (
    get_back_to_menu_keyboard,
    get_main_menu_keyboard,
    get_portfolio_keyboard,
    get_subscription_keyboard,
)

router = Router()
logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# Хелперы
# ------------------------------------------------------------------

async def check_subscription(bot: Bot, user_id: int) -> bool:
    """Вернёт ``True`` если подписка не требуется или уже есть."""
    if not CHANNEL_ID:
        return True
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_ID, user_id=user_id)
        return member.status in ("member", "administrator", "creator")
    except Exception as exc:
        logger.warning("Не удалось проверить подписку %s: %s", user_id, exc)
        return False


async def ensure_user_exists(
    telegram_id: int,
    username: str | None,
    first_name: str | None,
    last_name: str | None,
) -> None:
    """Сохраняет нового пользователя при первом ``/start``."""
    async with async_session_factory() as session:
        exists = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        if exists.scalar_one_or_none() is None:
            session.add(User(
                telegram_id=telegram_id,
                username=username,
                first_name=first_name,
                last_name=last_name,
            ))
            await session.commit()
            logger.info("Новый пользователь: %s (%s)", telegram_id, username)


# ------------------------------------------------------------------
# /start
# ------------------------------------------------------------------

@router.message(CommandStart())
async def cmd_start(message: Message, bot: Bot):
    """Точка входа: сохранение → проверка подписки → главное меню."""
    await ensure_user_exists(
        message.from_user.id,
        message.from_user.username,
        message.from_user.first_name,
        message.from_user.last_name,
    )

    if not await check_subscription(bot, message.from_user.id):
        await message.answer(
            "❌ <b>Для использования бота необходимо подписаться на канал!</b>\n\n"
            "Подпишитесь и нажмите «Я подписался» 👇",
            reply_markup=get_subscription_keyboard(),
        )
        return

    await message.answer(
        f"👋 Привет, <b>{message.from_user.first_name}</b>!\n\n"
        "Добро пожаловать в бот записи на маникюр! 💅\n"
        "Выберите действие в меню 👇",
        reply_markup=get_main_menu_keyboard(message.from_user.id),
    )


# ------------------------------------------------------------------
# Проверка подписки
# ------------------------------------------------------------------

@router.callback_query(F.data == "check_sub")
async def cb_check_sub(callback: CallbackQuery, bot: Bot):
    """Обработка кнопки «✅ Я подписался»."""
    if not await check_subscription(bot, callback.from_user.id):
        await callback.answer("❌ Вы ещё не подписались!", show_alert=True)
        return

    await callback.message.edit_text(
        "✅ <b>Спасибо за подписку!</b>\n\nВыберите действие 👇",
        reply_markup=get_main_menu_keyboard(callback.from_user.id),
    )
    await callback.answer()


# ------------------------------------------------------------------
# Возврат в главное меню (сбрасывает FSM!)
# ------------------------------------------------------------------

@router.callback_query(F.data == "back_to_menu")
async def cb_back_to_menu(callback: CallbackQuery, state: FSMContext):
    """
    Возврат в меню из любого раздела.
    **Важно:** сбрасывает FSM, чтобы пользователь не застревал в состоянии.
    """
    await state.clear()

    kb = get_main_menu_keyboard(callback.from_user.id)
    text = "👇 <b>Главное меню</b>"

    if callback.message.photo:
        await callback.message.delete()
        await callback.message.answer(text, reply_markup=kb)
    else:
        try:
            await callback.message.edit_text(text, reply_markup=kb)
        except Exception:
            await callback.message.answer(text, reply_markup=kb)

    await callback.answer()


# ------------------------------------------------------------------
# 💰 Прайс
# ------------------------------------------------------------------

@router.callback_query(F.data == "menu_price")
async def cb_price(callback: CallbackQuery):
    """Прайс-лист из БД."""
    price_text = await get_price()
    await callback.message.edit_text(
        f"💰 <b>Прайс-лист:</b>\n\n{price_text}",
        reply_markup=get_back_to_menu_keyboard(),
    )
    await callback.answer()


# ------------------------------------------------------------------
# 📸 Портфолио
# ------------------------------------------------------------------

@router.callback_query(F.data == "menu_portfolio")
async def cb_portfolio(callback: CallbackQuery):
    """Портфолио с пагинацией; админ видит кнопку удаления."""
    photos = await get_portfolio_photos()

    if not photos:
        await callback.message.edit_text(
            "📸 <b>Портфолио</b>\n\nПока пусто — мастер скоро добавит фото! 🎨",
            reply_markup=get_back_to_menu_keyboard(),
        )
        await callback.answer()
        return

    kb = get_portfolio_keyboard(0, len(photos), is_admin=(callback.from_user.id == ADMIN_ID))
    await callback.message.answer_photo(
        photo=photos[0].file_id,
        caption=f"📸 Фото 1 / {len(photos)}",
        reply_markup=kb,
    )
    try:
        await callback.message.delete()
    except Exception:
        pass  # Сообщение уже удалено — штатная ситуация
    await callback.answer()


# ------------------------------------------------------------------
# 📞 Контакты
# ------------------------------------------------------------------

@router.callback_query(F.data == "menu_contacts")
async def cb_contacts(callback: CallbackQuery):
    """Контактная информация из БД."""
    contacts_text = await get_contacts()
    await callback.message.edit_text(
        f"📞 <b>Контакты:</b>\n\n{contacts_text}",
        reply_markup=get_back_to_menu_keyboard(),
    )
    await callback.answer()

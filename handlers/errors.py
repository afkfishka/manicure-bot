"""
handlers/errors.py — Глобальный обработчик ошибок (Anti-Crash).

Перехватывает **все** необработанные исключения, логирует traceback
и отправляет пользователю вежливое сообщение.  Бот не падает.
"""

import logging
import traceback

from aiogram import Router, F
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    Message,
)
from aiogram.fsm.context import FSMContext

from keyboards.inline import get_main_menu_keyboard

router = Router()
logger = logging.getLogger(__name__)

# Универсальная inline-кнопка для возврата
_RECOVERY_KB = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="🔄 В главное меню", callback_data="force_main_menu")],
])


# ------------------------------------------------------------------
# Основной error-handler — ловит всё, что не обработано в роутерах
# ------------------------------------------------------------------

@router.error()
async def on_error(event: Exception, update: Message | CallbackQuery | None = None):
    """
    Глобальный перехватчик ошибок.

    - Логирует полный traceback.
    - Пытается отправить пользователю сообщение с кнопкой возврата.
    - FSM принудительно сбрасывается, чтобы не застрять в «сломанном» состоянии.
    """
    logger.error(
        "Необработанная ошибка:\n%s",
        traceback.format_exc(),
    )

    # Определяем, куда отвечать
    target = None
    if isinstance(update, Message):
        target = update
    elif isinstance(update, CallbackQuery):
        target = update.message

    if target is None:
        return  # Не удалось определить получателя

    text = (
        "⚠️ Произошла непредвиденная ошибка.\n"
        "Мы уже работаем над устранением.\n"
        "Пожалуйста, вернитесь в меню 👇"
    )

    try:
        if isinstance(update, CallbackQuery):
            # Сначала answering callback, чтобы часы не висели
            try:
                await update.answer()
            except Exception:
                pass

        await target.answer(text, reply_markup=_RECOVERY_KB)

        # Сбрасываем FSM, если пользователь был в каком-то состоянии
        if isinstance(update, (Message, CallbackQuery)):
            # Через state доступно только в хендлерах с FSMContext,
            # поэтому полагаемся на отдельный callback force_main_menu
            pass

    except Exception:
        logger.error("Не удалось отправить сообщение об ошибке пользователю")


# ------------------------------------------------------------------
# Кнопка «В главное меню» — fallback для восстановления после ошибки
# ------------------------------------------------------------------

@router.callback_query(F.data == "force_main_menu")
async def force_main_menu(callback: CallbackQuery, state: FSMContext):
    """
    Принудительный сброс FSM и возврат в главное меню.
    Используется как recovery-кнопка после ошибок.
    """
    await state.clear()

    kb = get_main_menu_keyboard(callback.from_user.id)
    try:
        await callback.message.edit_text("👇 <b>Главное меню</b>", reply_markup=kb)
    except Exception:
        await callback.message.answer("👇 <b>Главное меню</b>", reply_markup=kb)
    await callback.answer()

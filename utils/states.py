"""
utils/states.py — FSM-состояния (aiogram.fsm).

Группы состояний для разных сценариев:
  - AdminStates  : действия администратора
  - UserBooking  : процесс записи клиента на маникюр
"""

from aiogram.fsm.state import StatesGroup, State


class AdminStates(StatesGroup):
    """Состояния админ-панели."""
    # --- Расписание (создание слотов через календарь) ---
    select_date = State()   # Выбор даты в inline-календаре
    enter_times = State()   # Ввод времени через запятую

    # --- Портфолио ---
    adding_portfolio_photo    = State()
    deleting_portfolio_photo  = State()

    # --- Контент ---
    editing_price    = State()   # Ввод нового текста прайса
    editing_contacts = State()   # Ввод нового текста контактов


class UserBooking(StatesGroup):
    """Состояния процесса записи клиента."""
    select_date = State()
    select_time = State()
    enter_phone = State()
    confirm     = State()

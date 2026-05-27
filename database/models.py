"""
database/models.py — ORM-модели SQLAlchemy 2.0.

Таблицы:
  - Users        : пользователи бота
  - Portfolio    : фотографии портфолио (file_id)
  - Price        : текст прайс-листа (одна строка)
  - Slots        : свободные слоты дата/время
  - Appointments : записи клиентов на слоты
"""

from datetime import datetime
import enum

from sqlalchemy import (
    BigInteger, Boolean, Date, DateTime, Enum, ForeignKey,
    Integer, String, Time, func
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


# ========== Базовый класс ==========

class Base(DeclarativeBase):
    """Базовый класс для всех моделей."""
    pass


# ========== Enum'ы ==========

class AppointmentStatus(enum.Enum):
    """Статусы записи."""
    PENDING   = "pending"      # Ожидает подтверждения
    CONFIRMED = "confirmed"    # Подтверждена
    CANCELLED = "cancelled"    # Отменена
    COMPLETED = "completed"    # Завершена (после визита)


# ========== Модели ==========

class User(Base):
    """Пользователь бота (клиент)."""
    __tablename__ = "users"

    id:          Mapped[int]            = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int]            = mapped_column(BigInteger, unique=True, nullable=False, index=True)
    username:    Mapped[str | None]     = mapped_column(String(255), nullable=True)
    first_name:  Mapped[str | None]     = mapped_column(String(255), nullable=True)
    last_name:   Mapped[str | None]     = mapped_column(String(255), nullable=True)
    phone:       Mapped[str | None]     = mapped_column(String(20), nullable=True)
    created_at:  Mapped[datetime]       = mapped_column(DateTime, server_default=func.now())

    # Связь: один пользователь → много записей
    appointments: Mapped[list["Appointment"]] = relationship(
        "Appointment", back_populates="user"
    )

    def __repr__(self) -> str:
        return f"<User(telegram_id={self.telegram_id}, name={self.first_name})>"


class Portfolio(Base):
    """Фотография портфолио. Храним Telegram file_id."""
    __tablename__ = "portfolio"

    id:        Mapped[int]            = mapped_column(Integer, primary_key=True, autoincrement=True)
    file_id:   Mapped[str]            = mapped_column(String(500), nullable=False)
    caption:   Mapped[str | None]     = mapped_column(String(1000), nullable=True)
    added_at:  Mapped[datetime]       = mapped_column(DateTime, server_default=func.now())

    def __repr__(self) -> str:
        return f"<Portfolio(id={self.id})>"


class Price(Base):
    """Прайс-лист — хранится как единый текст (одна строка в таблице)."""
    __tablename__ = "price"

    id:          Mapped[int]       = mapped_column(Integer, primary_key=True, autoincrement=True)
    text:        Mapped[str]       = mapped_column(String(4000), nullable=False,
                                                   default="Прайс-лист пока не заполнен.")
    updated_at:  Mapped[datetime]  = mapped_column(DateTime, server_default=func.now(),
                                                   onupdate=func.now())

    def __repr__(self) -> str:
        return f"<Price(id={self.id})>"


class Contacts(Base):
    """Контактная информация — хранится как единый текст (одна строка)."""
    __tablename__ = "contacts"

    id:          Mapped[int]       = mapped_column(Integer, primary_key=True, autoincrement=True)
    text:        Mapped[str]       = mapped_column(String(4000), nullable=False,
                                                   default="📱 Телефон: +7 (XXX) XXX-XX-XX\n"
                                                           "📍 Адрес: г. Город, ул. Улица, д. 1\n"
                                                           "⏰ Время работы: 09:00 – 21:00\n\n"
                                                           "💬 Написать напрямую: @your_username")
    updated_at:  Mapped[datetime]  = mapped_column(DateTime, server_default=func.now(),
                                                   onupdate=func.now())

    def __repr__(self) -> str:
        return f"<Contacts(id={self.id})>"


class Slot(Base):
    """Свободный слот для записи (дата + время)."""
    __tablename__ = "slots"

    id:         Mapped[int]          = mapped_column(Integer, primary_key=True, autoincrement=True)
    date:       Mapped[datetime]     = mapped_column(Date, nullable=False)
    time:       Mapped[datetime]     = mapped_column(Time, nullable=False)
    is_booked:  Mapped[bool]         = mapped_column(Boolean, default=False)

    # Связь: один слот → одна запись (uselist=False)
    appointment: Mapped["Appointment | None"] = relationship(
        "Appointment", back_populates="slot", uselist=False
    )

    def __repr__(self) -> str:
        return f"<Slot(id={self.id}, date={self.date}, time={self.time}, booked={self.is_booked})>"


class Appointment(Base):
    """Запись клиента на маникюр."""
    __tablename__ = "appointments"

    id:            Mapped[int]              = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id:       Mapped[int]              = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    slot_id:       Mapped[int]              = mapped_column(Integer, ForeignKey("slots.id"), nullable=False)
    status:        Mapped[AppointmentStatus] = mapped_column(
        Enum(AppointmentStatus), default=AppointmentStatus.PENDING
    )
    reminder_sent: Mapped[bool]             = mapped_column(Boolean, default=False)
    created_at:    Mapped[datetime]         = mapped_column(DateTime, server_default=func.now())

    # Связи
    user: Mapped["User"]   = relationship("User", back_populates="appointments")
    slot: Mapped["Slot"]   = relationship("Slot", back_populates="appointment")

    def __repr__(self) -> str:
        return f"<Appointment(id={self.id}, user={self.user_id}, slot={self.slot_id}, status={self.status})>"

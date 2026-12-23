import uuid
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Self

from sqlalchemy import DateTime, ForeignKey, Numeric, String, Text, false, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column, relationship, selectinload

from app.models import base

if TYPE_CHECKING:
    from app.models.user import User


class Patient(base.TimestampMixin, base.Base):
    """Someone the doctor follows. Theirs is the doctor who registered them; `user_id` is their own access, from the
    invite they accepted."""

    __tablename__ = 'patients'

    id: Mapped[int] = mapped_column(primary_key=True)
    doctor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id'))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('users.id', ondelete='SET NULL'), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(255))  # none: followed all the same, only not invited
    height_m: Mapped[Decimal] = mapped_column(Numeric(3, 2))
    conditions: Mapped[str] = mapped_column(Text, server_default='')  # one per line
    medications: Mapped[str] = mapped_column(Text, server_default='')  # one per line
    nutritionist: Mapped[bool] = mapped_column(server_default=false())
    consented_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # One invite at a time: a new one replaces it. Only the hash of the token is kept.
    invite_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    invite_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    doctor: Mapped['User'] = relationship(foreign_keys=[doctor_id], lazy='raise')

    @classmethod
    async def find_by_id(cls, session: AsyncSession, id: int) -> Self | None:
        return await session.scalar(select(cls).where(cls.id == id).options(selectinload(cls.doctor)))

    @classmethod
    async def find_by_doctor(cls, session: AsyncSession, doctor_id: uuid.UUID) -> Sequence[Self]:
        stmt = (select(cls).where(cls.doctor_id == doctor_id).order_by(cls.name, cls.id)
                .options(selectinload(cls.doctor)))
        return (await session.scalars(stmt)).all()

    @classmethod
    async def find_by_invite_hash(cls, session: AsyncSession, invite_token_hash: str) -> Self | None:
        stmt = select(cls).where(cls.invite_token_hash == invite_token_hash).options(selectinload(cls.doctor))
        return await session.scalar(stmt)

    @classmethod
    async def find_by_user(cls, session: AsyncSession, user_id: uuid.UUID) -> Self | None:
        return await session.scalar(select(cls).where(cls.user_id == user_id).options(selectinload(cls.doctor)))

from collections.abc import Sequence
from datetime import datetime
from typing import Self

from sqlalchemy import DateTime, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    # Assumes every model has `id`.
    @classmethod
    async def find_by_id(cls, session: AsyncSession, id: int) -> Self | None:
        return await session.get(cls, id)

    # ponytail: unpaginated, add limit/offset when collections grow
    @classmethod
    async def find_all(cls, session: AsyncSession) -> Sequence[Self]:
        return (await session.scalars(select(cls).order_by(cls.id))).all()

    @classmethod
    async def find_by_ids(cls, session: AsyncSession, ids: list[int]) -> Sequence[Self]:
        return (await session.scalars(select(cls).where(cls.id.in_(ids)))).all()


class TimestampMixin:
    # eager_defaults: server-generated values (timestamps, computed columns) come back via RETURNING
    # on INSERT and UPDATE; otherwise reading them after a flush lazy-loads (MissingGreenlet in async).
    __mapper_args__ = {'eager_defaults': True}

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

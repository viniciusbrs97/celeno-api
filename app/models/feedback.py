import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Self

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, SmallInteger, String, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column, relationship, selectinload

from app.models import base

if TYPE_CHECKING:
    from app.models.user import User


class Feedback(base.Base):
    """What a doctor or a patient thought of the system: a rating from 1 to 5 and, if they want, a comment. Goes along
    with its author when they are deleted."""

    __tablename__ = 'feedbacks'
    __table_args__ = (CheckConstraint('rating BETWEEN 1 AND 5', name='ck_feedbacks_rating'),)
    __mapper_args__ = {'eager_defaults': True}  # `created_at` comes back on INSERT

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    rating: Mapped[int] = mapped_column(SmallInteger)
    comment: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped['User'] = relationship(lazy='raise')

    @classmethod
    async def find_latest(cls, session: AsyncSession, limit: int) -> Sequence[Self]:
        stmt = (select(cls).order_by(cls.created_at.desc(), cls.id.desc()).limit(limit)
                .options(selectinload(cls.user)))
        return (await session.scalars(stmt)).all()

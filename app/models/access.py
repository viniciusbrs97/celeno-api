import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Self

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column, relationship, selectinload

from app.models import base

if TYPE_CHECKING:
    from app.models.patient import Patient
    from app.models.user import User


class Access(base.Base):
    """A login, or someone opening a patient's record: who, what, whom and when. Never what was read. Goes along
    with the user or the patient when they are deleted."""

    __tablename__ = 'accesses'
    __table_args__ = (CheckConstraint("action IN ('login', 'patient-read')", name='ck_accesses_action'),)
    __mapper_args__ = {'eager_defaults': True}  # `at` comes back on INSERT

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    action: Mapped[str] = mapped_column(String(20))
    patient_id: Mapped[int | None] = mapped_column(ForeignKey('patients.id', ondelete='CASCADE'))  # on a read
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped['User'] = relationship(lazy='raise')
    patient: Mapped['Patient | None'] = relationship(lazy='raise')

    @classmethod
    async def find_latest(cls, session: AsyncSession, limit: int) -> Sequence[Self]:
        stmt = (select(cls).order_by(cls.at.desc(), cls.id.desc()).limit(limit)
                .options(selectinload(cls.user), selectinload(cls.patient)))
        return (await session.scalars(stmt)).all()

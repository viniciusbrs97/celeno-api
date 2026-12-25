import uuid
from collections.abc import Sequence
from datetime import datetime
from typing import TYPE_CHECKING, Self

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column, relationship, selectinload

from app.models import base
from app.models.patient import Patient

if TYPE_CHECKING:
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
    async def find_latest(cls, session: AsyncSession, limit: int, doctor_id: uuid.UUID) -> Sequence[Self]:
        """What concerns the doctor: their own logins, their patients' logins, and the reads of their patients'
        records."""
        theirs = select(Patient.id).where(Patient.doctor_id == doctor_id)
        their_users = select(Patient.user_id).where(Patient.doctor_id == doctor_id, Patient.user_id.is_not(None))
        stmt = (select(cls)
                .where(or_(cls.user_id == doctor_id, cls.user_id.in_(their_users), cls.patient_id.in_(theirs)))
                .order_by(cls.at.desc(), cls.id.desc()).limit(limit)
                .options(selectinload(cls.user), selectinload(cls.patient)))
        return (await session.scalars(stmt)).all()

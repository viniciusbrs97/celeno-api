import datetime
from collections.abc import Sequence
from decimal import Decimal
from typing import Self

from sqlalchemy import CheckConstraint, Date, ForeignKey, Numeric, String, UniqueConstraint, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.models import base


class FollowUp(base.TimestampMixin, base.Base):
    """A visit of a patient: the weight and, if any, the pen and dose, copied from the catalog that day."""

    __tablename__ = 'follow_ups'
    __table_args__ = (
        UniqueConstraint('patient_id', 'date', name='uq_follow_ups_patient_date'),
        CheckConstraint('(pen_brand IS NULL) = (pen_dose_mg IS NULL)', name='ck_follow_ups_pen'),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey('patients.id', ondelete='CASCADE'))
    date: Mapped[datetime.date] = mapped_column(Date)
    weight_kg: Mapped[Decimal] = mapped_column(Numeric(5, 1))
    pen_brand: Mapped[str | None] = mapped_column(String(100))
    pen_dose_mg: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))

    @classmethod
    async def find_by_patient(cls, session: AsyncSession, patient_id: int) -> Sequence[Self]:
        return (await session.scalars(select(cls).where(cls.patient_id == patient_id).order_by(cls.date))).all()

    @classmethod
    async def find_by_patient_and_date(cls, session: AsyncSession, patient_id: int,
                                       date: datetime.date) -> Self | None:
        return await session.scalar(select(cls).where(cls.patient_id == patient_id, cls.date == date))

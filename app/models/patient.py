import uuid
from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Self

from sqlalchemy import Column, DateTime, ForeignKey, Numeric, String, Table, delete, false, func, insert, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column, relationship, selectinload

from app.models import base

if TYPE_CHECKING:
    from app.models.disease import Disease
    from app.models.medication import Medication
    from app.models.user import User

# What the record picks from the doctor's lists. Deleting the patient takes their links; an item in some record cannot
# be deleted from its list.
patient_diseases = Table(
    'patient_diseases', base.Base.metadata,
    Column('patient_id', ForeignKey('patients.id', ondelete='CASCADE'), primary_key=True),
    Column('disease_id', ForeignKey('diseases.id', ondelete='RESTRICT'), primary_key=True),
)
patient_medications = Table(
    'patient_medications', base.Base.metadata,
    Column('patient_id', ForeignKey('patients.id', ondelete='CASCADE'), primary_key=True),
    Column('medication_id', ForeignKey('medications.id', ondelete='RESTRICT'), primary_key=True),
)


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
    nutritionist: Mapped[bool] = mapped_column(server_default=false())
    consented_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # One invite at a time: a new one replaces it. Only the hash of the token is kept.
    invite_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    invite_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    doctor: Mapped['User'] = relationship(foreign_keys=[doctor_id], lazy='raise')
    # Read only: link_diseases and link_medications write them.
    diseases: Mapped[list['Disease']] = relationship(secondary=patient_diseases, viewonly=True, lazy='raise')
    medications: Mapped[list['Medication']] = relationship(secondary=patient_medications, viewonly=True, lazy='raise')

    @classmethod
    def _select(cls):
        """Along with the doctor and the lists, which the record shows."""
        return select(cls).options(selectinload(cls.doctor), selectinload(cls.diseases), selectinload(cls.medications))

    @classmethod
    async def find_by_id(cls, session: AsyncSession, id: int) -> Self | None:
        return await session.scalar(cls._select().where(cls.id == id))

    @classmethod
    async def find_by_doctor(cls, session: AsyncSession, doctor_id: uuid.UUID) -> Sequence[Self]:
        return (await session.scalars(cls._select().where(cls.doctor_id == doctor_id).order_by(cls.name, cls.id))).all()

    @classmethod
    async def find_by_invite_hash(cls, session: AsyncSession, invite_token_hash: str) -> Self | None:
        return await session.scalar(cls._select().where(cls.invite_token_hash == invite_token_hash))

    @classmethod
    async def find_by_user(cls, session: AsyncSession, user_id: uuid.UUID) -> Self | None:
        return await session.scalar(cls._select().where(cls.user_id == user_id))

    @staticmethod
    async def count_linked(session: AsyncSession, table: Table, column: str, id: int) -> int:
        """How many records have that disease or medication."""
        return await session.scalar(select(func.count()).select_from(table).where(table.c[column] == id))

    async def link(self, session: AsyncSession, table: Table, column: str, ids: list[int]) -> None:
        """The record's whole list again."""
        await session.execute(delete(table).where(table.c.patient_id == self.id))
        if ids:
            await session.execute(insert(table), [{'patient_id': self.id, column: id} for id in ids])

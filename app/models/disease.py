from collections.abc import Sequence
from typing import Self

from sqlalchemy import Index, String, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.models import base


class Disease(base.TimestampMixin, base.Base):
    """A disease of the doctor's list, by its ICD-10 code. Neither the code nor the name repeats."""

    __tablename__ = 'diseases'
    __table_args__ = (Index('uq_diseases_name', text('lower(name)'), unique=True),)

    id: Mapped[int] = mapped_column(primary_key=True)
    cid: Mapped[str] = mapped_column(String(10), unique=True)  # in capitals, like E66 or K76.0
    name: Mapped[str] = mapped_column(String(255))

    @classmethod
    async def find_by_cid(cls, session: AsyncSession, cid: str) -> Self | None:
        return await session.scalar(select(cls).where(cls.cid == cid))

    @classmethod
    async def find_by_name(cls, session: AsyncSession, name: str) -> Self | None:
        """Ignoring case."""
        return await session.scalar(select(cls).where(func.lower(cls.name) == name.lower()))

    @classmethod
    async def find_all(cls, session: AsyncSession) -> Sequence[Self]:
        """In CID order."""
        return (await session.scalars(select(cls).order_by(cls.cid))).all()

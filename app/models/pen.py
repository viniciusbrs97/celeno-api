from decimal import Decimal
from typing import Self

from sqlalchemy import Index, Numeric, String, func, select, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.models import base


class Pen(base.TimestampMixin, base.Base):
    """An injectable pen of the doctor's catalog: its brand and the doses it comes in."""

    __tablename__ = 'pens'
    __table_args__ = (Index('uq_pens_brand', text('lower(brand)'), unique=True),)

    id: Mapped[int] = mapped_column(primary_key=True)
    brand: Mapped[str] = mapped_column(String(100))
    doses_mg: Mapped[list[Decimal]] = mapped_column(ARRAY(Numeric(5, 2)))  # in order, no repeats

    @classmethod
    async def find_by_brand(cls, session: AsyncSession, brand: str) -> Self | None:
        """Ignoring case."""
        return await session.scalar(select(cls).where(func.lower(cls.brand) == brand.lower()))

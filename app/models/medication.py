from collections.abc import Sequence
from decimal import Decimal
from typing import Self

from sqlalchemy import CheckConstraint, Index, Numeric, String, func, select, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.models import base

# The routes and units a medication can have; the order is the one the doctor sees.
ROUTES = ('subcutaneous', 'oral_drops', 'oral_tablets', 'intramuscular', 'transdermal', 'sublingual', 'intravenous',
          'topical')
UNITS = ('mg', 'mcg', 'mg/mL', 'UI', 'mcg/h', '%')


def _one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


class Medication(base.TimestampMixin, base.Base):
    """A medication of the doctor's list. A pen (always subcutaneous, in mg) is what a follow-up picks; a general one
    has its own route and unit. The same name is two medications when the route differs (drops and tablets)."""

    __tablename__ = 'medications'
    __table_args__ = (
        Index('uq_medications_name_route', text('lower(name)'), 'route', unique=True),
        CheckConstraint("category IN ('pen', 'general')", name='ck_medications_category'),
        CheckConstraint(_one_of('route', ROUTES), name='ck_medications_route'),
        CheckConstraint(_one_of('unit', UNITS), name='ck_medications_unit'),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(100))
    route: Mapped[str] = mapped_column(String(20))
    unit: Mapped[str | None] = mapped_column(String(10))  # none when there is no concentration
    concentrations: Mapped[list[Decimal]] = mapped_column(ARRAY(Numeric(7, 2)), server_default='{}')  # in order

    @classmethod
    async def find_by_name_and_route(cls, session: AsyncSession, name: str, route: str) -> Self | None:
        """The name ignoring case."""
        return await session.scalar(select(cls).where(func.lower(cls.name) == name.lower(), cls.route == route))

    @classmethod
    async def find_all(cls, session: AsyncSession) -> Sequence[Self]:
        """The pens first, then by name."""
        return (await session.scalars(select(cls).order_by(cls.category.desc(), func.lower(cls.name), cls.id))).all()

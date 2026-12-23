from collections.abc import Sequence
from typing import Self

from sqlalchemy import ForeignKey, String, false, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import base
from app.models.customer import Customer


class Unit(base.TimestampMixin, base.Base):
    """A site of a customer: the place where the work happens."""

    __tablename__ = 'units'

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey('customers.id'), index=True)
    name: Mapped[str] = mapped_column(String(255))
    code: Mapped[str | None] = mapped_column(String(50))
    city: Mapped[str | None] = mapped_column(String(100))  # ours, checked against the cities table
    state: Mapped[str | None] = mapped_column(String(3))  # a UF, checked against the states table
    deleted: Mapped[bool] = mapped_column(server_default=false())

    customer: Mapped['Customer'] = relationship(back_populates='units')

    @classmethod
    async def find_by_customer(cls, session: AsyncSession, customer_id: int) -> Sequence[Self]:
        stmt = select(cls).where(cls.customer_id == customer_id, cls.deleted.is_(False)).order_by(cls.name)
        return (await session.scalars(stmt)).all()

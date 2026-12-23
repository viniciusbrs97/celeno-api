from typing import TYPE_CHECKING, Any, Self

from sqlalchemy import CheckConstraint, String, false, func, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models import base

if TYPE_CHECKING:
    from app.models.unit import Unit


class Customer(base.TimestampMixin, base.Base):
    __tablename__ = 'customers'
    __table_args__ = (CheckConstraint("person_type IN ('individual', 'company')", name='ck_customers_person_type'),)

    id: Mapped[int] = mapped_column(primary_key=True)
    person_type: Mapped[str] = mapped_column(String(10))  # individual or company
    name: Mapped[str] = mapped_column(String(255))  # legal name for a company
    trade_name: Mapped[str | None] = mapped_column(String(255))
    code: Mapped[str | None] = mapped_column(String(50))  # the customer's id in the client's ERP
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(20))
    # Shown and edited as a whole, never queried: {zip_code, street, number, complement, district, city, state};
    # state and city are ours (MT, Sorriso).
    address: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    deleted: Mapped[bool] = mapped_column(server_default=false())

    units: Mapped[list['Unit']] = relationship(back_populates='customer')

    @classmethod
    async def find_by_code(cls, session: AsyncSession, code: str) -> Self | None:
        """Active customer with this code, ignoring case."""
        return await session.scalar(select(cls).where(func.lower(cls.code) == code.lower(), cls.deleted.is_(False)))

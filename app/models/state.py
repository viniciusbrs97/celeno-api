from collections.abc import Sequence
from typing import Self

from sqlalchemy import ForeignKey, String, UniqueConstraint, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.models import base

# Reference data: the rows come with the migrations, never from the API.


class Country(base.Base):
    __tablename__ = 'countries'

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(2), unique=True)  # ISO 3166-1 alpha-2 (BR)
    name: Mapped[str] = mapped_column(String(100))

    @classmethod
    async def find_all(cls, session: AsyncSession) -> Sequence[Self]:
        return (await session.scalars(select(cls).order_by(cls.name))).all()

    @classmethod
    async def find_by_code(cls, session: AsyncSession, code: str) -> Self | None:
        return await session.scalar(select(cls).where(cls.code == code.upper()))


class State(base.Base):
    """A first-level division of a country: a UF in Brazil, a provincia in Argentina."""

    __tablename__ = 'states'
    __table_args__ = (UniqueConstraint('country_id', 'abbreviation'),)

    id: Mapped[int] = mapped_column(primary_key=True)
    country_id: Mapped[int] = mapped_column(ForeignKey('countries.id'))
    abbreviation: Mapped[str] = mapped_column(String(3))  # MT; the ISO 3166-2 code without the country
    name: Mapped[str] = mapped_column(String(100))

    @classmethod
    async def find_by_abbreviation(cls, session: AsyncSession, country_code: str, abbreviation: str) -> Self | None:
        stmt = select(cls).join(Country).where(Country.code == country_code.upper(),
                                               cls.abbreviation == abbreviation.upper())
        return await session.scalar(stmt)

    @classmethod
    async def find_by_country(cls, session: AsyncSession, country_id: int) -> Sequence[Self]:
        return (await session.scalars(select(cls).where(cls.country_id == country_id).order_by(cls.name))).all()


class City(base.Base):
    """A municipality. Brazilian ones carry the IBGE code, the same the address lookup gives for a CEP."""

    __tablename__ = 'cities'

    id: Mapped[int] = mapped_column(primary_key=True)
    state_id: Mapped[int] = mapped_column(ForeignKey('states.id'), index=True)
    name: Mapped[str] = mapped_column(String(100))
    ibge_code: Mapped[int | None] = mapped_column(unique=True)

    @classmethod
    async def find_by_name(cls, session: AsyncSession, state_id: int, name: str) -> Self | None:
        """Ignoring case; no state has two cities with the same name."""
        return await session.scalar(select(cls).where(cls.state_id == state_id,
                                                      func.lower(cls.name) == name.strip().lower()))

    @classmethod
    async def find_by_state(cls, session: AsyncSession, state_id: int) -> Sequence[Self]:
        return (await session.scalars(select(cls).where(cls.state_id == state_id).order_by(cls.name))).all()

from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession

from app import exceptions, models
from app.domain import base, services


class UnitEntity(base.BaseEntity):
    repository = models.Unit
    columns = ('customer_id', 'name', 'code', 'city', 'state')

    def __init__(self, customer_id: int, name: str, code: str | None = None, city: str | None = None,
                 state: str | None = None, instance: models.Unit | None = None):
        super().__init__(instance)
        self._customer_id = customer_id
        self._name = name
        self._code = code
        self._city = city
        self._state = state

    @classmethod
    async def create_with_id(cls, session: AsyncSession, id: int) -> Self:
        instance = await models.Unit.find_by_id(session, id)
        if instance is None:
            raise exceptions.UnitNotFound(f'unit {id} not found')
        return cls.create_with_instance(instance)

    @property
    def customer_id(self) -> int:
        return self._customer_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def code(self) -> str | None:
        return self._code

    @property
    def city(self) -> str | None:
        return self._city

    @property
    def state(self) -> str | None:
        return self._state

    async def _check(self, session: AsyncSession) -> None:
        """A unit tells where it is or says nothing; told, the place must be ours, and is kept as we write it."""
        if not self.state and not self.city:
            return
        state_factory = services.WorldwideService.get_a_state_factory()
        state = await state_factory.create_with_abbreviation(session, self.state or '')
        city = await state.find_city(session, self.city or '')
        self._state, self._city = state.abbreviation, city.name

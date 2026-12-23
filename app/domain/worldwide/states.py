from typing import Any, Self

from sqlalchemy.ext.asyncio import AsyncSession

from app import exceptions, models
from app.domain import base
from app.domain.worldwide import cities


class StateEntity(base.BaseEntity):
    repository = models.State
    hidden_fields = frozenset({'country_id'})

    # ponytail: Brazil unless told otherwise; take the country from the payload when there are others.
    @classmethod
    async def create_with_abbreviation(cls, session: AsyncSession, abbreviation: str,
                                       country_code: str = 'BR') -> Self:
        """abbreviation: the UF in Brazil (MT), any case."""
        instance = await models.State.find_by_abbreviation(session, country_code, abbreviation)
        if instance is None:
            raise exceptions.StateNotFound(f'state {abbreviation} of {country_code} not found')
        return cls(instance)

    @property
    def abbreviation(self) -> str:
        return self._instance.abbreviation

    @property
    def name(self) -> str:
        return self._instance.name

    async def find_city(self, session: AsyncSession, name: str) -> cities.CityEntity:
        """By name, any case; a city of another state is not found."""
        instance = await models.City.find_by_name(session, self.id, name)
        if instance is None:
            raise exceptions.CityNotFound(f'city {name} not found in {self.abbreviation}')
        return cities.CityEntity.create_with_instance(instance)

    async def listing_cities(self, session: AsyncSession) -> list[dict[str, Any]]:
        """By name."""
        return [cities.CityEntity.create_with_instance(instance).to_dict()
                for instance in await models.City.find_by_state(session, self.id)]

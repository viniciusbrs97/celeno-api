from typing import Any, Self

from sqlalchemy.ext.asyncio import AsyncSession

from app import exceptions, models
from app.domain import base
from app.domain.worldwide import states


class CountryEntity(base.BaseEntity):
    repository = models.Country

    @classmethod
    async def create_with_code(cls, session: AsyncSession, code: str) -> Self:
        """code: the ISO 3166-1 alpha-2 (BR), any case."""
        instance = await models.Country.find_by_code(session, code)
        if instance is None:
            raise exceptions.CountryNotFound(f'country {code} not found')
        return cls(instance)

    @property
    def code(self) -> str:
        return self._instance.code

    @property
    def name(self) -> str:
        return self._instance.name

    async def listing_states(self, session: AsyncSession) -> list[dict[str, Any]]:
        """By name."""
        return [states.StateEntity.create_with_instance(instance).to_dict()
                for instance in await models.State.find_by_country(session, self.id)]

from typing import Any, Self

from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncSession

from app import models


class BaseEntity:
    """A domain object, with its own attributes. It comes from the database (create_with_id, create_with_instance) or is
    new (create): only save makes it persist."""

    # Hook: each entity points to its model.
    repository: type[models.Base]
    # Hook: the attributes the entity is initialized with, which save writes in the columns of the same name.
    columns: tuple[str, ...] = ()
    # Columns left out of to_dict().
    hidden_fields: frozenset[str] = frozenset({'deleted'})

    def __init__(self, instance: models.Base | None = None):
        self._instance = instance  # its row: None until the first save

    @classmethod
    def create_with_instance(cls, instance: models.Base) -> Self:
        return cls(**{column: getattr(instance, column) for column in cls.columns}, instance=instance)

    @classmethod
    async def create_with_id(cls, session: AsyncSession, id: int) -> Self:
        # Hook: each entity looks itself up and raises its own NotFound exception.
        raise NotImplementedError

    @classmethod
    async def create(cls, session: AsyncSession, data: dict[str, Any]) -> Self:
        """An existing one ({'id': ...}) or a new one, from its attributes."""
        if 'id' in data:
            return await cls.create_with_id(session, data['id'])
        return cls(**data)

    @classmethod
    async def create_all(cls, session: AsyncSession) -> list[Self]:
        return [cls.create_with_instance(instance) for instance in await cls.repository.find_all(session)]

    @property
    def id(self) -> Any:
        return None if self._instance is None else self._instance.id

    def replace(self, data: dict[str, Any]) -> None:
        """The whole data again: what is missing is cleared."""
        for attribute, value in data.items():
            setattr(self, f'_{attribute}', value)

    async def _check(self, session: AsyncSession) -> None:
        # Hook: each entity checks itself before being saved, and raises its own exception.
        pass

    async def save(self, session: AsyncSession) -> None:
        await self._check(session)
        if self._instance is None:
            self._instance = self.repository()
        for column in self.columns:
            setattr(self._instance, column, getattr(self, f'_{column}'))
        session.add(self._instance)
        await session.flush()

    async def delete(self, session: AsyncSession) -> None:
        """Soft delete: the row stays, lookups stop finding it."""
        self._instance.deleted = True
        session.add(self._instance)
        await session.flush()

    def to_dict(self) -> dict[str, Any]:
        """Column values in snake_case; the api layer converts the keys to camelCase."""
        attrs = inspect(self._instance).mapper.column_attrs
        return {attr.key: getattr(self._instance, attr.key) for attr in attrs if attr.key not in self.hidden_fields}

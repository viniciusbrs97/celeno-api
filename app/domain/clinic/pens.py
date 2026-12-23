from decimal import Decimal
from typing import Any, Self

from sqlalchemy.ext.asyncio import AsyncSession

from app import exceptions, models
from app.domain import base


class PenEntity(base.BaseEntity):
    """A pen of the doctor's catalog. A follow-up copies its brand and dose: changing or deleting a pen never rewrites
    the history."""

    repository = models.Pen
    columns = ('brand', 'doses_mg')

    def __init__(self, brand: str, doses_mg: list[Decimal], instance: models.Pen | None = None):
        super().__init__(instance)
        self._brand = brand
        self._doses_mg = doses_mg
        self._tidy()

    @classmethod
    async def create_with_id(cls, session: AsyncSession, id: int) -> Self:
        instance = await models.Pen.find_by_id(session, id)
        if instance is None:
            raise exceptions.PenNotFound(f'pen {id} not found')
        return cls.create_with_instance(instance)

    @property
    def brand(self) -> str:
        return self._brand

    @property
    def doses_mg(self) -> list[Decimal]:
        return self._doses_mg

    def check_dose(self, dose_mg: Decimal) -> None:
        """Raises PenDoseNotFound when the pen does not come in that dose."""
        if dose_mg not in self.doses_mg:
            raise exceptions.PenDoseNotFound(f'{self.brand} does not come in {dose_mg} mg')

    def replace(self, data: dict[str, Any]) -> None:
        super().replace(data)
        self._tidy()

    async def _check(self, session: AsyncSession) -> None:
        found = await models.Pen.find_by_brand(session, self.brand)
        if found is not None and found.id != self.id:
            raise exceptions.PenBrandTaken(f'{self.brand} is already in the catalog')

    def _tidy(self) -> None:
        self._brand = self._brand.strip()
        self._doses_mg = sorted(set(self._doses_mg))

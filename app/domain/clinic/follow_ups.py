import datetime
from decimal import Decimal
from typing import Self
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import exceptions, models
from app.core import config
from app.domain import base
from app.domain.clinic import medications


class FollowUpEntity(base.BaseEntity):
    """A visit of a patient: the weight, and the pen with its dose as the catalog had them that day."""

    repository = models.FollowUp
    columns = ('patient_id', 'date', 'weight_kg', 'pen_brand', 'pen_dose_mg')

    def __init__(self, patient_id: int, date: datetime.date, weight_kg: Decimal, pen_brand: str | None = None,
                 pen_dose_mg: Decimal | None = None, instance: models.FollowUp | None = None):
        super().__init__(instance)
        self._patient_id = patient_id
        self._date = date
        self._weight_kg = weight_kg
        self._pen_brand = pen_brand
        self._pen_dose_mg = pen_dose_mg

    @classmethod
    async def create_with_id(cls, session: AsyncSession, id: int) -> Self:
        instance = await models.FollowUp.find_by_id(session, id)
        if instance is None:
            raise exceptions.FollowUpNotFound(f'follow-up {id} not found')
        return cls.create_with_instance(instance)

    @classmethod
    async def create_all_of_patient(cls, session: AsyncSession, patient_id: int) -> list[Self]:
        """In date order."""
        return [cls.create_with_instance(instance)
                for instance in await models.FollowUp.find_by_patient(session, patient_id)]

    @property
    def patient_id(self) -> int:
        return self._patient_id

    @property
    def weight_kg(self) -> Decimal:
        return self._weight_kg

    def choose_pen(self, pen: medications.MedicationEntity | None, dose_mg: Decimal | None) -> None:
        """Copies the name and the dose, once the pen says it comes in that dose; None clears both. Raises NotAPen
        for a general medication."""
        if pen is None:
            self._pen_brand = self._pen_dose_mg = None
            return
        if not pen.is_pen:
            raise exceptions.NotAPen(f'{pen.name} is not a pen')
        pen.check_dose(dose_mg)
        self._pen_brand, self._pen_dose_mg = pen.name, dose_mg

    async def save(self, session: AsyncSession) -> None:
        try:
            await super().save(session)
        except IntegrityError as exc:  # another one of the same day, saved meanwhile
            raise exceptions.FollowUpDateTaken(f'there is already a follow-up on {self._date}') from exc

    async def _check(self, session: AsyncSession) -> None:
        """Past dates are fine (copying the paper records); the future is not, nor two on the same day."""
        if self._date > datetime.datetime.now(ZoneInfo(config.TIMEZONE)).date():
            raise exceptions.FollowUpDateInFuture(f'{self._date} has not come yet')
        found = await models.FollowUp.find_by_patient_and_date(session, self.patient_id, self._date)
        if found is not None and found.id != self.id:
            raise exceptions.FollowUpDateTaken(f'there is already a follow-up on {self._date}')

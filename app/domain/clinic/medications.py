from decimal import Decimal
from typing import Any, Self

from sqlalchemy.ext.asyncio import AsyncSession

from app import exceptions, models
from app.domain import base

PEN_MAX_DOSE_MG = Decimal(50)


class MedicationEntity(base.BaseEntity):
    """A medication of the doctor's list. A pen is always subcutaneous and in mg, and comes in at least one dose: a
    follow-up picks one and copies its name and dose, so changing or deleting a pen never rewrites the history."""

    repository = models.Medication
    columns = ('category', 'name', 'route', 'unit', 'concentrations')

    def __init__(self, category: str, name: str, route: str | None = None, unit: str | None = None,
                 concentrations: list[Decimal] | None = None, instance: models.Medication | None = None):
        super().__init__(instance)
        self._category = category
        self._name = name
        self._route = route
        self._unit = unit
        self._concentrations = concentrations or []
        self._tidy()

    @classmethod
    async def create_with_id(cls, session: AsyncSession, id: int) -> Self:
        instance = await models.Medication.find_by_id(session, id)
        if instance is None:
            raise exceptions.MedicationNotFound(f'medication {id} not found')
        return cls.create_with_instance(instance)

    @property
    def name(self) -> str:
        return self._name

    @property
    def is_pen(self) -> bool:
        return self._category == 'pen'

    def check_dose(self, dose_mg: Decimal) -> None:
        """Raises PenDoseNotFound when the pen does not come in that dose."""
        if dose_mg not in self._concentrations:
            raise exceptions.PenDoseNotFound(f'{self.name} does not come in {dose_mg} mg')

    async def delete(self, session: AsyncSession) -> None:
        """Raises InUse while some patient record has it."""
        patients = await models.Patient.count_linked(session, models.patient.patient_medications, 'medication_id', self.id)
        if patients:
            raise exceptions.InUse(f'{self.name} is in {patients} patient records', patients)
        await super().delete(session)

    def replace(self, data: dict[str, Any]) -> None:
        super().replace(data)
        self._concentrations = self._concentrations or []
        self._tidy()

    async def _check(self, session: AsyncSession) -> None:
        self._check_complete()
        found = await models.Medication.find_by_name_and_route(session, self.name, self._route)
        if found is not None and found.id != self.id:
            raise exceptions.MedicationTaken(f'{self.name} is already in the list')

    def _check_complete(self) -> None:
        if self.is_pen and not self._concentrations:
            raise exceptions.InvalidMedication('a pen comes in at least one dose')
        if self.is_pen and self._concentrations[-1] > PEN_MAX_DOSE_MG:
            raise exceptions.InvalidMedication(f'a pen dose goes up to {PEN_MAX_DOSE_MG} mg')
        if self._route is None:
            raise exceptions.InvalidMedication('a general medication needs its route')
        if self._concentrations and self._unit is None:
            raise exceptions.InvalidMedication('the concentrations need their unit')

    def _tidy(self) -> None:
        self._name = self._name.strip()
        self._concentrations = sorted(set(self._concentrations))
        if self.is_pen:
            self._route, self._unit = 'subcutaneous', 'mg'
        elif not self._concentrations:
            self._unit = None

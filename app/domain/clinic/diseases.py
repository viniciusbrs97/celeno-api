import re
from typing import Any, Self

from sqlalchemy.ext.asyncio import AsyncSession

from app import exceptions, models
from app.domain import base

# As in the ICD-10: a letter and two digits, and maybe a dot and one or two more (E66, K76.0).
CID = re.compile(r'[A-Z][0-9]{2}(\.[0-9]{1,2})?')


class DiseaseEntity(base.BaseEntity):
    """A disease of the doctor's list, which the patient record picks from."""

    repository = models.Disease
    columns = ('cid', 'name')

    def __init__(self, cid: str, name: str, instance: models.Disease | None = None):
        super().__init__(instance)
        self._cid = cid
        self._name = name
        self._tidy()

    @classmethod
    async def create_with_id(cls, session: AsyncSession, id: int) -> Self:
        instance = await models.Disease.find_by_id(session, id)
        if instance is None:
            raise exceptions.DiseaseNotFound(f'disease {id} not found')
        return cls.create_with_instance(instance)

    async def delete(self, session: AsyncSession) -> None:
        """Raises InUse while some patient record has it."""
        patients = await models.Patient.count_linked(session, models.patient.patient_diseases, 'disease_id', self.id)
        if patients:
            raise exceptions.InUse(f'{self._cid} is in {patients} patient records', patients)
        await super().delete(session)

    def replace(self, data: dict[str, Any]) -> None:
        super().replace(data)
        self._tidy()

    async def _check(self, session: AsyncSession) -> None:
        if not CID.fullmatch(self._cid):
            raise exceptions.InvalidCid(f'{self._cid} is not an ICD-10 code')
        found = await models.Disease.find_by_cid(session, self._cid)
        if found is not None and found.id != self.id:
            raise exceptions.CidTaken(f'{self._cid} is already in the list')
        found = await models.Disease.find_by_name(session, self._name)
        if found is not None and found.id != self.id:
            raise exceptions.DiseaseNameTaken(f'{self._name} is already in the list')

    def _tidy(self) -> None:
        self._cid = self._cid.strip().upper()
        self._name = self._name.strip()

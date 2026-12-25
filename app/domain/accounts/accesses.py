import uuid
from typing import Any, Self

from sqlalchemy.ext.asyncio import AsyncSession

from app import models
from app.core import config
from app.domain import base


class AccessEntity(base.BaseEntity):
    """A login ('login') or a read of a patient's record ('patient-read'), for the doctor to see who came in."""

    repository = models.Access
    columns = ('user_id', 'action', 'patient_id')

    def __init__(self, user_id: uuid.UUID, action: str, patient_id: int | None = None,
                 instance: models.Access | None = None):
        super().__init__(instance)
        self._user_id = user_id
        self._action = action
        self._patient_id = patient_id

    @classmethod
    async def create_all_latest(cls, session: AsyncSession, doctor_id: uuid.UUID) -> list[Self]:
        """What concerns the doctor (theirs and their patients'), newest first, only the last ACCESSES_SHOWN."""
        return [cls.create_with_instance(instance)
                for instance in await models.Access.find_latest(session, config.ACCESSES_SHOWN, doctor_id)]

    def to_dict(self) -> dict[str, Any]:
        """Who by name, and whose record on a read."""
        patient = self._instance.patient
        return {'id': self.id, 'action': self._action, 'at': self._instance.at, 'user_name': self._instance.user.name,
                'patient_name': None if patient is None else patient.name}

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, Self

from sqlalchemy.ext.asyncio import AsyncSession

from app import exceptions, models
from app.domain import base


class PatientEntity(base.BaseEntity):
    """Someone the doctor follows. Read by their doctor and by themselves; written only by their doctor."""

    repository = models.Patient
    columns = ('doctor_id', 'user_id', 'name', 'email', 'height_m', 'conditions', 'medications', 'nutritionist',
               'consented_at', 'invite_token_hash', 'invite_expires_at')
    hidden_fields = frozenset({'invite_token_hash'})

    def __init__(self, doctor_id: uuid.UUID, name: str, height_m: Decimal, email: str | None = None,
                 conditions: str = '', medications: str = '', nutritionist: bool = False,
                 user_id: uuid.UUID | None = None, consented_at: datetime | None = None,
                 invite_token_hash: str | None = None, invite_expires_at: datetime | None = None,
                 instance: models.Patient | None = None):
        super().__init__(instance)
        self._doctor_id = doctor_id
        self._user_id = user_id
        self._name = name
        self._email = self._lower(email)
        self._height_m = height_m
        self._conditions = conditions
        self._medications = medications
        self._nutritionist = nutritionist
        self._consented_at = consented_at
        self._invite_token_hash = invite_token_hash
        self._invite_expires_at = invite_expires_at

    @classmethod
    async def create_with_id(cls, session: AsyncSession, id: int) -> Self:
        instance = await models.Patient.find_by_id(session, id)
        if instance is None:
            raise exceptions.PatientNotFound(f'patient {id} not found')
        return cls.create_with_instance(instance)

    @classmethod
    async def create_all_of_doctor(cls, session: AsyncSession, doctor_id: uuid.UUID) -> list[Self]:
        instances = await models.Patient.find_by_doctor(session, doctor_id)
        return [cls.create_with_instance(instance) for instance in instances]

    @classmethod
    async def create_with_user_id(cls, session: AsyncSession, user_id: uuid.UUID) -> Self:
        instance = await models.Patient.find_by_user(session, user_id)
        if instance is None:
            raise exceptions.PatientNotFound(f'no patient for the user {user_id}')
        return cls.create_with_instance(instance)

    @property
    def doctor_id(self) -> uuid.UUID:
        return self._doctor_id

    @property
    def user_id(self) -> uuid.UUID | None:
        return self._user_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def email(self) -> str | None:
        return self._email

    @property
    def height_m(self) -> Decimal:
        return self._height_m

    def check_reader(self, user_id: uuid.UUID | None) -> None:
        """Their doctor or themselves; raises NotAllowed."""
        if user_id is None or user_id not in (self.doctor_id, self.user_id):
            raise exceptions.NotAllowed('this patient is not yours to see')

    def check_writer(self, user_id: uuid.UUID | None) -> None:
        """Only their doctor; raises NotAllowed."""
        if user_id is None or user_id != self.doctor_id:
            raise exceptions.NotAllowed('only their doctor changes this patient')

    def replace(self, data: dict[str, Any]) -> None:
        super().replace(data)
        self._email = self._lower(self._email)

    async def save(self, session: AsyncSession) -> None:
        await super().save(session)
        await session.refresh(self._instance, ['doctor'])  # her name goes along with the patient

    async def delete_with_everything(self, session: AsyncSession, confirmed: bool) -> None:
        """The patient and all their data, for real (LGPD erasure): only once confirmed."""
        if not confirmed:
            raise exceptions.DeletionNeedsConfirmation()
        await self.delete(session)

    def to_dict(self) -> dict[str, Any]:
        return super().to_dict() | {'doctor_name': self._instance.doctor.name}

    @staticmethod
    def _lower(email: str | None) -> str | None:
        return email.strip().lower() if email else None

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Self

from sqlalchemy.ext.asyncio import AsyncSession

from app import exceptions, models
from app.core import config
from app.domain import base
from app.domain.clinic import follow_ups, pens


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

    @classmethod
    async def create_with_invite(cls, session: AsyncSession, token: str) -> Self:
        """The patient of a valid invite link; raises InviteNotFound (unknown, used, expired, or no email to log in
        with anymore)."""
        instance = await models.Patient.find_by_invite_hash(session, cls._hash(token))
        if instance is None or instance.email is None or instance.invite_expires_at <= datetime.now(UTC):
            raise exceptions.InviteNotFound()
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

    @property
    def first_name(self) -> str:
        return self.name.split()[0]

    def invite(self) -> dict[str, Any]:
        """A new one-time link, replacing the one before; {'link', 'expires_at'}. Only the hash of the token is kept:
        the link is shown once. Raises PatientEmailMissing."""
        if not self.email:
            raise exceptions.PatientEmailMissing("register the patient's email to invite them")
        token = secrets.token_urlsafe(32)
        self._invite_token_hash = self._hash(token)
        self._invite_expires_at = datetime.now(UTC) + timedelta(days=config.INVITE_DAYS)
        return {'link': f'{config.FRONT_URL}/convite/{token}', 'expires_at': self._invite_expires_at}

    def accept(self, user_id: uuid.UUID) -> None:
        """The patient consented and has their access: the link is used up."""
        self._user_id = user_id
        self._consented_at = datetime.now(UTC)
        self._invite_token_hash = self._invite_expires_at = None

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

    def bmi_for(self, weight_kg: Decimal) -> Decimal:
        """Weight over height squared, with one decimal: always from today's height, so editing it recalculates
        every BMI (fine for adults)."""
        return (weight_kg / self.height_m ** 2).quantize(Decimal('0.1'), ROUND_HALF_UP)

    async def listing_follow_ups(self, session: AsyncSession) -> list[dict[str, Any]]:
        return [self._with_bmi(follow_up)
                for follow_up in await follow_ups.FollowUpEntity.create_all_of_patient(session, self.id)]

    async def add_follow_up(self, session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
        """data: {'date', 'weight_kg', 'pen_id', 'dose_mg'}; the pen is one of the catalog."""
        follow_up = await follow_ups.FollowUpEntity.create(
            session, {'patient_id': self.id, 'date': data['date'], 'weight_kg': data['weight_kg']})
        follow_up.choose_pen(await self._pen(session, data['pen_id']), data['dose_mg'])
        await follow_up.save(session)
        return self._with_bmi(follow_up)

    async def edit_follow_up(self, session: AsyncSession, follow_up: follow_ups.FollowUpEntity,
                             data: dict[str, Any]) -> dict[str, Any]:
        """The same data as add_follow_up; without 'pen_id', the saved brand and dose stay (changing the catalog
        never rewrites a visit). One of another patient is not found here."""
        if follow_up.patient_id != self.id:
            raise exceptions.FollowUpNotFound(f'follow-up {follow_up.id} not found')
        follow_up.replace({'date': data['date'], 'weight_kg': data['weight_kg']})
        if 'pen_id' in data:
            follow_up.choose_pen(await self._pen(session, data['pen_id']), data.get('dose_mg'))
        await follow_up.save(session)
        return self._with_bmi(follow_up)

    async def delete_with_everything(self, session: AsyncSession, confirmed: bool) -> None:
        """The patient and all their data, for real (LGPD erasure): only once confirmed."""
        if not confirmed:
            raise exceptions.DeletionNeedsConfirmation()
        await self.delete(session)

    @property
    def doctor(self) -> dict[str, Any]:
        """Their doctor's name and specialty: the line under the brand that the patient sees."""
        return {'name': self._instance.doctor.name, 'specialty': self._instance.doctor.specialty}

    def to_dict(self) -> dict[str, Any]:
        return super().to_dict() | {'doctor_name': self._instance.doctor.name}

    def _with_bmi(self, follow_up: follow_ups.FollowUpEntity) -> dict[str, Any]:
        return follow_up.to_dict() | {'bmi': self.bmi_for(follow_up.weight_kg)}

    @staticmethod
    async def _pen(session: AsyncSession, pen_id: int | None) -> pens.PenEntity | None:
        return None if pen_id is None else await pens.PenEntity.create_with_id(session, pen_id)

    @staticmethod
    def _hash(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    @staticmethod
    def _lower(email: str | None) -> str | None:
        return email.strip().lower() if email else None

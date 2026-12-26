import contextlib
import logging
from typing import Any, Self

from sqlalchemy.ext.asyncio import AsyncSession

from app import exceptions
from app.domain import services

logger = logging.getLogger(__name__)


class Factories:
    """The factories, handed out by the services only when someone asks for one."""

    @classmethod
    def create(cls) -> Self:
        return cls()

    @property
    def user(self):
        return services.AccountsService.get_a_user_factory()

    @property
    def access(self):
        return services.AccountsService.get_an_access_factory()

    @property
    def feedback(self):
        return services.AccountsService.get_a_feedback_factory()

    @property
    def patient(self):
        return services.ClinicService.get_a_patient_factory()

    @property
    def medication(self):
        return services.ClinicService.get_a_medication_factory()

    @property
    def disease(self):
        return services.ClinicService.get_a_disease_factory()

    @property
    def follow_up(self):
        return services.ClinicService.get_a_follow_up_factory()


class User:
    """Whoever is using the system: the authenticated user (`me`), the visitor with no session yet, or the system
    itself for service calls. Every use case starts with a method here."""

    def __init__(self, user_dict: dict[str, Any] | None = None, credentials: Any = None):
        self.__user_dict = user_dict
        self.credentials = credentials
        self.factories = Factories.create()

    @classmethod
    def create(cls, user_dict: dict[str, Any] | None = None, credentials: Any = None) -> Self:
        return cls(user_dict, credentials)

    @classmethod
    async def create_with_token(cls, session: AsyncSession, token: str | None) -> Self:
        """The user of the session token; raises NotAuthenticated. The token stays as the user's credentials."""
        user = await Factories.create().user.create(session, {'token': token})
        await user.authenticate(session)
        return cls.create(user.to_dict(), token)

    @property
    def id(self) -> Any:
        """Who did it, in what is recorded; None for the system."""
        return (self.__user_dict or {}).get('id')

    @property
    def role(self) -> str | None:
        """'admin', 'doctor' or 'patient'; None for a visitor or the system."""
        return (self.__user_dict or {}).get('role')

    # What a visitor (no session yet) can do.

    async def create_admin(self, session: AsyncSession, name: str, email: str, password: str) -> dict[str, Any]:
        """The admin's account, made by our command: there is no open sign-up. The admin registers the doctors."""
        user = await self.factories.user.create(session, {'name': name, 'email': email, 'role': 'admin'})
        await user.sign_up(session, password)
        return user.to_dict()

    async def create_local_user(self, session: AsyncSession, email: str, password: str) -> None:
        """The first access of a local install: a doctor named after her email, unless the email is already
        registered. The identity provider down is a warning: the next start tries again."""
        name = email.strip().lower().split('@')[0]
        user = await self.factories.user.create(session, {'name': name, 'email': email, 'role': 'doctor'})
        try:
            await user.sign_up(session, password)
        except exceptions.EmailAlreadyRegistered:
            return
        except exceptions.AuthUnavailable:
            logger.warning('could not create the local user: the identity provider is unavailable', exc_info=True)

    async def get_invite(self, session: AsyncSession, token: str) -> dict[str, Any]:
        """Only the first name: the link may have been forwarded to someone else."""
        patient = await self.factories.patient.create_with_invite(session, token)
        return {'first_name': patient.first_name}

    async def accept_invite(self, session: AsyncSession, token: str, password: str) -> dict[str, Any]:
        """The patient consents and sets a password, and comes back logged in. The first time creates their access;
        a new link changes the password and the email of the access they have."""
        patient = await self.factories.patient.create_with_invite(session, token)
        if patient.user_id is None:
            user = await self.factories.user.create(
                session, {'name': patient.name, 'email': patient.email, 'role': 'patient'})
            async with user.signing_up(session, password):
                patient.accept(user.id)
                await patient.save(session)
        else:
            user = await self.factories.user.create_with_id(session, patient.user_id)
            await user.change_credentials(session, patient.email, password)
            patient.accept(user.id)
            await patient.save(session)
            await session.commit()
        return await self.log_in(session, user.email, password)

    async def log_in(self, session: AsyncSession, email: str, password: str) -> dict[str, Any]:
        user = await self.factories.user.create(session, {'email': email})
        await user.log_in(session, password)
        await self._record(session, user.id, 'login')
        return {'user': user.to_dict(), 'token': user.token, 'expires_at': user.expires_at}

    async def log_out(self, session: AsyncSession) -> None:
        user = await self.factories.user.create(session, {'token': self.credentials})
        await user.log_out()

    async def get_profile(self, session: AsyncSession) -> dict[str, Any]:
        """Who is logged in; a patient also gets the id of their record, where the front takes them, and their doctor's
        name, for the line under the brand."""
        return await self._profile(session, dict(self.__user_dict or {}))

    async def edit_profile(self, session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
        """One's own name, email and password, always with the current password. A new email or password changes the
        login, which ends every session, and comes back logged in again (not recorded: no one entered the system).
        A patient's name is their record's, which their doctor changes; their new email goes to the record too.
        {'user': the profile, 'token' and 'expires_at' of the new session, or None when the login did not change}."""
        user = await self.factories.user.create_with_id(session, self.id)
        await user.confirm_password(data['current_password'])
        if self.role == 'patient' and data['name'] != user.name:
            raise exceptions.NotAllowed("a patient's name is their record's: their doctor changes it")
        email, new_password = data['email'].strip().lower(), data['new_password'] or None
        password = new_password or data['current_password']
        changes_login = email != user.email or new_password is not None
        user.replace({'name': data['name']})
        async with contextlib.AsyncExitStack() as saving:
            if changes_login:
                await saving.enter_async_context(
                    user.changing_credentials(session, email, password, data['current_password']))
            else:
                await user.save(session)
            if self.role == 'patient':
                patient = await self.factories.patient.create_with_user_id(session, user.id)
                patient.replace({'email': email})
                await patient.save(session)
            await session.commit()
        token = expires_at = None
        if changes_login:
            try:
                await user.log_in(session, password)
                token, expires_at = user.token, user.expires_at
            except exceptions.AuthUnavailable:  # saved all the same: with no session, they log in again
                logger.warning('profile of user %s saved, but the new session did not open', user.id)
        return {'user': await self._profile(session, user.to_dict()), 'token': token, 'expires_at': expires_at}

    async def _profile(self, session: AsyncSession, profile: dict[str, Any]) -> dict[str, Any]:
        if profile.get('role') == 'patient':
            try:
                patient = await self.factories.patient.create_with_user_id(session, profile['id'])
                profile['patient_id'], profile['doctor_name'] = patient.id, patient.doctor_name
            except exceptions.PatientNotFound:
                profile['patient_id'], profile['doctor_name'] = None, None
        return profile

    async def list_accesses(self, session: AsyncSession) -> list[dict[str, Any]]:
        self._check_doctor()
        return [access.to_dict() for access in await self.factories.access.create_all_latest(session, self.id)]

    async def _record(self, session: AsyncSession, user_id: Any, action: str, patient_id: int | None = None) -> None:
        access = await self.factories.access.create(session, {'user_id': user_id, 'action': action,
                                                              'patient_id': patient_id})
        await access.save(session)
        await session.commit()

    # The feedback: doctors and patients say what they thought of the system, and the admin reads it.

    async def send_feedback(self, session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
        if self.role not in ('doctor', 'patient'):
            raise exceptions.NotAllowed('only a doctor or a patient sends feedback')
        feedback = await self.factories.feedback.create(session, data | {'user_id': self.id})
        await feedback.save(session)
        await session.commit()
        return feedback.to_dict()

    async def list_feedbacks(self, session: AsyncSession) -> list[dict[str, Any]]:
        self._check_admin()
        return [feedback.to_admin_dict() for feedback in await self.factories.feedback.create_all_latest(session)]

    def _check_admin(self) -> None:
        if self.role != 'admin':
            raise exceptions.NotAllowed('only the admin can do this')

    def _check_doctor(self) -> None:
        if self.role != 'doctor':
            raise exceptions.NotAllowed('only the doctor can do this')

    # The doctors: the admin registers them with a one-time link, and the doctor sets their own password.

    async def list_doctors(self, session: AsyncSession) -> list[dict[str, Any]]:
        self._check_admin()
        return [doctor.to_doctor_dict() for doctor in await self.factories.user.create_all_doctors(session)]

    async def register_doctor(self, session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
        """A doctor with no access yet, whose email is taken from now on, and the link for the admin to send;
        {'doctor', 'link', 'expires_at'}."""
        self._check_admin()
        doctor = await self.factories.user.create(
            session, {'name': data['name'], 'email': data['email'], 'role': 'doctor'})
        invite = doctor.invite()
        await doctor.save(session)
        await session.commit()
        return {'doctor': doctor.to_doctor_dict(), **invite}

    async def invite_doctor(self, session: AsyncSession, doctor_id: Any) -> dict[str, Any]:
        """A new link, replacing the one before: with an access already, it changes the doctor's password (how a
        forgotten one comes back, with no email)."""
        self._check_admin()
        doctor = await self.factories.user.create_doctor_with_id(session, doctor_id)
        invite = doctor.invite()
        await doctor.save(session)
        await session.commit()
        return invite

    async def delete_doctor(self, session: AsyncSession, doctor_id: Any) -> None:
        """Only a doctor with no patients; with an access, their identity goes too."""
        self._check_admin()
        doctor = await self.factories.user.create_doctor_with_id(session, doctor_id)
        patients = len(await self.factories.patient.create_all_of_doctor(session, doctor.id))
        if patients:
            raise exceptions.DoctorHasPatients(f'the doctor has {patients} patients', patients)
        await doctor.delete_with_identity(session)

    async def get_doctor_invite(self, session: AsyncSession, token: str) -> dict[str, Any]:
        """Only the title and the first name: the link may have been forwarded to someone else."""
        doctor = await self.factories.user.create_with_invite(session, token)
        return {'short_name': doctor.short_name}

    async def accept_doctor_invite(self, session: AsyncSession, token: str, password: str) -> dict[str, Any]:
        """The doctor sets a password and comes back logged in."""
        doctor = await self.factories.user.create_with_invite(session, token)
        await doctor.accept_invite(session, password)
        return await self.log_in(session, doctor.email, password)

    # The patients: their doctor writes, the patient only reads their own.

    async def list_patients(self, session: AsyncSession) -> list[dict[str, Any]]:
        self._check_doctor()
        return [patient.to_dict() for patient in await self.factories.patient.create_all_of_doctor(session, self.id)]

    async def get_patient(self, session: AsyncSession, patient_id: int) -> dict[str, Any]:
        """Recorded: who opened whose record."""
        patient = await self.factories.patient.create_with_id(session, patient_id)
        patient.check_reader(self.id)
        await self._record(session, self.id, 'patient-read', patient.id)
        return patient.to_dict()

    async def register_patient(self, session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
        self._check_doctor()
        patient = await self.factories.patient.create(session, data | {'doctor_id': self.id})
        await patient.save(session)
        await session.commit()
        return patient.to_dict()

    async def edit_patient(self, session: AsyncSession, patient_id: int, data: dict[str, Any]) -> dict[str, Any]:
        """A name correction reaches their access too (the access log shows it). The email of the access changes
        only with a new link, which the patient accepts."""
        patient = await self._patient_to_write(session, patient_id)
        patient.replace(data)
        await patient.save(session)
        if patient.user_id is not None:
            user = await self.factories.user.create_with_id(session, patient.user_id)
            user.replace({'name': patient.name})
            await user.save(session)
        await session.commit()
        return patient.to_dict()

    async def delete_patient(self, session: AsyncSession, patient_id: int, confirmed: bool) -> None:
        """Everything of theirs, their access included (LGPD erasure)."""
        patient = await self._patient_to_write(session, patient_id)
        await patient.delete_with_everything(session, confirmed)
        if patient.user_id is not None:
            user = await self.factories.user.create_with_id(session, patient.user_id)
            await user.delete_with_identity(session)
        await session.commit()

    async def invite_patient(self, session: AsyncSession, patient_id: int) -> dict[str, Any]:
        """A one-time link for the doctor to send. One email is one access: refused when the patient's email is
        someone else's."""
        patient = await self._patient_to_write(session, patient_id)
        invite = patient.invite()
        try:
            owner = await self.factories.user.create_with_email(session, patient.email)
        except exceptions.UserNotFound:
            owner = None
        if owner is not None and owner.id != patient.user_id:
            raise exceptions.EmailAlreadyRegistered(f'{patient.email} is already registered')
        await patient.save(session)
        await session.commit()
        return invite

    # The follow-ups of a patient, each with the BMI.

    async def list_follow_ups(self, session: AsyncSession, patient_id: int) -> list[dict[str, Any]]:
        patient = await self.factories.patient.create_with_id(session, patient_id)
        patient.check_reader(self.id)
        return await patient.listing_follow_ups(session)

    async def register_follow_up(self, session: AsyncSession, patient_id: int, data: dict[str, Any]) -> dict[str, Any]:
        patient = await self._patient_to_write(session, patient_id)
        created = await patient.add_follow_up(session, data)
        await session.commit()
        return created

    async def edit_follow_up(self, session: AsyncSession, follow_up_id: int, data: dict[str, Any]) -> dict[str, Any]:
        follow_up = await self.factories.follow_up.create_with_id(session, follow_up_id)
        patient = await self._patient_to_write(session, follow_up.patient_id)
        edited = await patient.edit_follow_up(session, follow_up, data)
        await session.commit()
        return edited

    async def delete_follow_up(self, session: AsyncSession, follow_up_id: int) -> None:
        follow_up = await self.factories.follow_up.create_with_id(session, follow_up_id)
        await self._patient_to_write(session, follow_up.patient_id)
        await follow_up.delete(session)
        await session.commit()

    # The doctor's list of medications: pens and general ones.

    async def list_medications(self, session: AsyncSession) -> list[dict[str, Any]]:
        self._check_doctor()
        return [medication.to_dict() for medication in await self.factories.medication.create_all(session)]

    async def register_medication(self, session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
        self._check_doctor()
        medication = await self.factories.medication.create(session, data)
        await medication.save(session)
        await session.commit()
        return medication.to_dict()

    async def edit_medication(self, session: AsyncSession, medication_id: int, data: dict[str, Any]) -> dict[str, Any]:
        self._check_doctor()
        medication = await self.factories.medication.create_with_id(session, medication_id)
        medication.replace(data)
        await medication.save(session)
        await session.commit()
        return medication.to_dict()

    async def delete_medication(self, session: AsyncSession, medication_id: int) -> None:
        self._check_doctor()
        medication = await self.factories.medication.create_with_id(session, medication_id)
        await medication.delete(session)
        await session.commit()

    # The doctor's list of diseases.

    async def list_diseases(self, session: AsyncSession) -> list[dict[str, Any]]:
        self._check_doctor()
        return [disease.to_dict() for disease in await self.factories.disease.create_all(session)]

    async def register_disease(self, session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
        self._check_doctor()
        disease = await self.factories.disease.create(session, data)
        await disease.save(session)
        await session.commit()
        return disease.to_dict()

    async def edit_disease(self, session: AsyncSession, disease_id: int, data: dict[str, Any]) -> dict[str, Any]:
        self._check_doctor()
        disease = await self.factories.disease.create_with_id(session, disease_id)
        disease.replace(data)
        await disease.save(session)
        await session.commit()
        return disease.to_dict()

    async def delete_disease(self, session: AsyncSession, disease_id: int) -> None:
        self._check_doctor()
        disease = await self.factories.disease.create_with_id(session, disease_id)
        await disease.delete(session)
        await session.commit()

    async def _patient_to_write(self, session: AsyncSession, patient_id: int) -> Any:
        patient = await self.factories.patient.create_with_id(session, patient_id)
        patient.check_writer(self.id)
        return patient

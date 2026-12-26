from importlib import import_module
from types import ModuleType

from app import class_property


class Service:
    """A door to what the domain does not import: another context or the infrastructure. The module behind it is only
    imported when someone asks for something there. The name of the service says what it hands out."""

    _domain: str | None = None

    class InvalidDomain(Exception):
        pass

    @class_property
    def domain(cls) -> ModuleType:
        if cls._domain is None:
            raise cls.InvalidDomain('You should use a specific service implementation')
        return import_module(cls._domain)


class AccountsService(Service):
    _domain = 'app.domain.accounts'

    @classmethod
    def get_a_user_factory(cls):
        return cls.domain.users.UserEntity

    @classmethod
    def get_an_access_factory(cls):
        return cls.domain.accesses.AccessEntity

    @classmethod
    def get_a_feedback_factory(cls):
        return cls.domain.feedbacks.FeedbackEntity


class ClinicService(Service):
    _domain = 'app.domain.clinic'

    @classmethod
    def get_a_patient_factory(cls):
        return cls.domain.patients.PatientEntity

    @classmethod
    def get_a_medication_factory(cls):
        return cls.domain.medications.MedicationEntity

    @classmethod
    def get_a_disease_factory(cls):
        return cls.domain.diseases.DiseaseEntity

    @classmethod
    def get_a_follow_up_factory(cls):
        return cls.domain.follow_ups.FollowUpEntity


class AuthService(Service):
    _domain = 'app.infrastructure.auth'

    @classmethod
    def get_authenticator(cls):
        return cls.domain.Authentication.create_authenticator()


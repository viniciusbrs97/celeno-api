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


class RegistryService(Service):
    _domain = 'app.domain.registry'

    @classmethod
    def get_a_customer_factory(cls):
        return cls.domain.customer.CustomerEntity

    @classmethod
    def get_a_unit_factory(cls):
        return cls.domain.units.UnitEntity


class WorldwideService(Service):
    _domain = 'app.domain.worldwide'

    @classmethod
    def get_a_country_factory(cls):
        return cls.domain.countries.CountryEntity

    @classmethod
    def get_a_state_factory(cls):
        return cls.domain.states.StateEntity


class AccountsService(Service):
    _domain = 'app.domain.accounts'

    @classmethod
    def get_a_user_factory(cls):
        return cls.domain.users.UserEntity


class AuthService(Service):
    _domain = 'app.infrastructure.auth'

    @classmethod
    def get_authenticator(cls):
        return cls.domain.Authentication.create_authenticator()


class ConnectionService(Service):
    _domain = 'app.infrastructure.connections'

    @classmethod
    def get_a_cep_connection(cls):
        return cls.domain.ViaCepConnection.create()

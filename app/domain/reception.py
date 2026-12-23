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
    def customer(self):
        return services.RegistryService.get_a_customer_factory()

    @property
    def unit(self):
        return services.RegistryService.get_a_unit_factory()

    @property
    def country(self):
        return services.WorldwideService.get_a_country_factory()

    @property
    def state(self):
        return services.WorldwideService.get_a_state_factory()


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

    # What a visitor (no session yet) can do.

    async def sign_up(self, session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
        """A visitor becomes a user. ponytail: open sign-up; an invitation or contract check goes here."""
        user = await self.factories.user.create(session, {'name': data['name'], 'email': data['email']})
        await user.sign_up(session, data['password'])
        return user.to_dict()

    async def create_local_user(self, session: AsyncSession, email: str, password: str) -> None:
        """The first access of a local install: signed up like anyone, named after its email, unless the email is
        already registered. The identity provider down is a warning: the next start tries again."""
        name = email.strip().lower().split('@')[0]
        user = await self.factories.user.create(session, {'name': name, 'email': email})
        try:
            await user.sign_up(session, password)
        except exceptions.EmailAlreadyRegistered:
            return
        except exceptions.AuthUnavailable:
            logger.warning('could not create the local user: the identity provider is unavailable', exc_info=True)

    async def log_in(self, session: AsyncSession, email: str, password: str) -> dict[str, Any]:
        user = await self.factories.user.create(session, {'email': email})
        await user.log_in(session, password)
        return {'user': user.to_dict(), 'token': user.token, 'expires_at': user.expires_at}

    async def log_out(self, session: AsyncSession) -> None:
        user = await self.factories.user.create(session, {'token': self.credentials})
        await user.log_out()

    def get_profile(self) -> dict[str, Any]:
        return dict(self.__user_dict or {})

    # The customers and their units.

    async def list_customers(self, session: AsyncSession) -> list[dict[str, Any]]:
        return [customer.to_dict() for customer in await self.factories.customer.create_all(session)]

    async def get_customer(self, session: AsyncSession, customer_id: int) -> dict[str, Any]:
        return (await self.factories.customer.create(session, {'id': customer_id})).to_dict()

    async def register_customer(self, session: AsyncSession, data: dict[str, Any]) -> dict[str, Any]:
        customer = await self.factories.customer.create(session, data)
        await customer.save(session)
        await session.commit()
        return customer.to_dict()

    async def edit_customer(self, session: AsyncSession, customer_id: int, data: dict[str, Any]) -> dict[str, Any]:
        customer = await self.factories.customer.create(session, {'id': customer_id})
        customer.replace(data)
        await customer.save(session)
        await session.commit()
        return customer.to_dict()

    async def delete_customer(self, session: AsyncSession, customer_id: int, confirmed: bool) -> None:
        customer = await self.factories.customer.create(session, {'id': customer_id})
        await customer.delete_with_units(session, confirmed)
        await session.commit()

    async def list_units(self, session: AsyncSession, customer_id: int) -> list[dict[str, Any]]:
        customer = await self.factories.customer.create(session, {'id': customer_id})
        return await customer.listing_units(session, self.credentials)

    async def register_unit(self, session: AsyncSession, customer_id: int, data: dict[str, Any]) -> dict[str, Any]:
        customer = await self.factories.customer.create(session, {'id': customer_id})
        unit = await customer.create_unit(session, data)
        await session.commit()
        return unit.to_dict()

    async def get_unit(self, session: AsyncSession, unit_id: int) -> dict[str, Any]:
        return (await self.factories.unit.create(session, {'id': unit_id})).to_dict()

    async def edit_unit(self, session: AsyncSession, unit_id: int, data: dict[str, Any]) -> dict[str, Any]:
        unit = await self.factories.unit.create(session, {'id': unit_id})
        unit.replace(data)
        await unit.save(session)
        await session.commit()
        return unit.to_dict()

    # The places, and the address a CEP gives.

    async def list_countries(self, session: AsyncSession) -> list[dict[str, Any]]:
        return [country.to_dict() for country in await self.factories.country.create_all(session)]

    async def list_states(self, session: AsyncSession, country_code: str) -> list[dict[str, Any]]:
        country = await self.factories.country.create_with_code(session, country_code)
        return await country.listing_states(session)

    async def list_cities(self, session: AsyncSession, country_code: str, abbreviation: str) -> list[dict[str, Any]]:
        state = await self.factories.state.create_with_abbreviation(session, abbreviation, country_code)
        return await state.listing_cities(session)

    async def find_address(self, cep: str) -> dict[str, Any]:
        """The address of a CEP, to fill a form; nothing is saved. The connection is asked for by the use case, not
        held by this class."""
        connection = services.ConnectionService.get_a_cep_connection()
        return await connection.find_address(cep)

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
        """'doctor' or 'patient'; None for a visitor or the system."""
        return (self.__user_dict or {}).get('role')

    # What a visitor (no session yet) can do.

    async def create_doctor(self, session: AsyncSession, name: str, email: str, password: str) -> dict[str, Any]:
        """The doctor's account, made by our command: there is no open sign-up."""
        user = await self.factories.user.create(session, {'name': name, 'email': email, 'role': 'doctor'})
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

    async def log_in(self, session: AsyncSession, email: str, password: str) -> dict[str, Any]:
        user = await self.factories.user.create(session, {'email': email})
        await user.log_in(session, password)
        return {'user': user.to_dict(), 'token': user.token, 'expires_at': user.expires_at}

    async def log_out(self, session: AsyncSession) -> None:
        user = await self.factories.user.create(session, {'token': self.credentials})
        await user.log_out()

    def get_profile(self) -> dict[str, Any]:
        return dict(self.__user_dict or {})

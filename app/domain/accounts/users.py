import contextlib
import hashlib
import logging
import re
import secrets
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any, Self

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app import exceptions, models
from app.core import config
from app.domain import base, services

logger = logging.getLogger(__name__)


class UserEntity(base.BaseEntity):
    """The account of a user. The data is ours; the password and the sessions are the identity provider's, where the
    user is an identity (auth_id). `reception.User` is who is using the system now."""

    repository = models.User
    columns = ('auth_id', 'name', 'email', 'role', 'invite_token_hash', 'invite_expires_at')
    hidden_fields = frozenset({'auth_id', 'invite_token_hash', 'invite_expires_at', 'created_at', 'updated_at'})

    def __init__(self, email: str | None = None, name: str | None = None, auth_id: uuid.UUID | None = None,
                 role: str = 'patient', token: str | None = None, invite_token_hash: str | None = None,
                 invite_expires_at: datetime | None = None, instance: models.User | None = None):
        super().__init__(instance)
        self._email = None if email is None else email.strip().lower()
        self._name = name
        self._auth_id = auth_id
        self._role = role
        self._token = token
        self._expires_at: datetime | None = None
        self._invite_token_hash = invite_token_hash
        self._invite_expires_at = invite_expires_at

    @classmethod
    async def create_with_id(cls, session: AsyncSession, id: uuid.UUID) -> Self:
        instance = await models.User.find_by_id(session, id)
        if instance is None:
            raise exceptions.UserNotFound(f'user {id} not found')
        return cls.create_with_instance(instance)

    @classmethod
    async def create_with_email(cls, session: AsyncSession, email: str) -> Self:
        """Ignoring case; raises UserNotFound."""
        instance = await models.User.find_by_email(session, email)
        if instance is None:
            raise exceptions.UserNotFound(f'no user with {email}')
        return cls.create_with_instance(instance)

    @classmethod
    async def create_with_auth_id(cls, session: AsyncSession, auth_id: str) -> Self:
        instance = await models.User.find_by_auth_id(session, uuid.UUID(auth_id))
        if instance is None:
            raise exceptions.UserNotFound(f'no user for the identity {auth_id}')
        return cls.create_with_instance(instance)

    @classmethod
    async def create_doctor_with_id(cls, session: AsyncSession, id: uuid.UUID) -> Self:
        """Raises DoctorNotFound, also for an admin or a patient."""
        instance = await models.User.find_by_id(session, id)
        if instance is None or instance.role != 'doctor':
            raise exceptions.DoctorNotFound(f'no doctor {id}')
        return cls.create_with_instance(instance)

    @classmethod
    async def create_all_doctors(cls, session: AsyncSession) -> list[Self]:
        """By name."""
        return [cls.create_with_instance(instance) for instance in await models.User.find_doctors(session)]

    @classmethod
    async def create_with_invite(cls, session: AsyncSession, token: str) -> Self:
        """The doctor of a valid invite link; raises InviteNotFound (unknown, used or expired)."""
        instance = await models.User.find_by_invite_hash(session, cls._hash(token))
        if instance is None or instance.role != 'doctor' or instance.invite_expires_at <= datetime.now(UTC):
            raise exceptions.InviteNotFound()
        return cls.create_with_instance(instance)

    @property
    def email(self) -> str | None:
        return self._email

    @property
    def name(self) -> str | None:
        return self._name

    @property
    def short_name(self) -> str:
        """The title and the first name: "Dra. Ana Souza" is "Dra. Ana"; with no title, only "Ana"."""
        words = (self._name or '').split()
        if len(words) > 1 and re.fullmatch(r'dra?\.?', words[0], re.IGNORECASE):
            return f'{words[0]} {words[1]}'
        return words[0] if words else ''

    @property
    def status(self) -> str:
        """A doctor's: 'active' with an identity; with none yet, 'pending' or 'expired', by their link."""
        if self._auth_id is not None:
            return 'active'
        if self._invite_expires_at is not None and self._invite_expires_at > datetime.now(UTC):
            return 'pending'
        return 'expired'

    def to_doctor_dict(self) -> dict[str, Any]:
        """For the admin's list: the link's validity only while there is no access."""
        return {'id': self.id, 'name': self.name, 'email': self.email, 'status': self.status,
                'invite_expires_at': None if self.status == 'active' else self._invite_expires_at}

    def invite(self) -> dict[str, Any]:
        """A new one-time link, replacing the one before; {'link', 'expires_at'}. Only the hash of the token is kept:
        the link is shown once."""
        token = secrets.token_urlsafe(32)
        self._invite_token_hash = self._hash(token)
        self._invite_expires_at = datetime.now(UTC) + timedelta(days=config.INVITE_DAYS)
        return {'link': f'{config.FRONT_URL}/convite-medico/{token}', 'expires_at': self._invite_expires_at}

    async def accept_invite(self, session: AsyncSession, password: str) -> None:
        """The doctor sets a password, committed: the first time creates the identity; with one already, the password
        changes and the sessions end. The link is used up; nothing changes if the provider refuses or is down."""
        self._invite_token_hash = self._invite_expires_at = None
        if self._auth_id is None:
            await self.sign_up(session, password)
            return
        await self.change_credentials(session, self.email, password)
        await session.commit()

    @property
    def token(self) -> str | None:
        """Of the session the user opened: it goes in the cookie, until expires_at."""
        return self._token

    @property
    def expires_at(self) -> datetime | None:
        return self._expires_at

    async def save(self, session: AsyncSession) -> None:
        try:
            await super().save(session)
        except IntegrityError as exc:  # someone signed up with the same email meanwhile
            raise exceptions.EmailAlreadyRegistered(f'{self.email} is already registered') from exc

    async def sign_up(self, session: AsyncSession, password: str) -> None:
        async with self.signing_up(session, password):
            pass

    @contextlib.asynccontextmanager
    async def signing_up(self, session: AsyncSession, password: str) -> AsyncIterator[None]:
        """The identity in the provider and the user here, all or none: what the block saves goes in the same commit.
        """
        await self._check(session)
        self._auth_id = uuid.UUID(await self._authenticator.create_identity(self.email, password))
        try:
            await self.save(session)
            yield
            await session.commit()
        except Exception:
            # The identity exists but our user does not: delete it, or the email stays taken in the provider.
            await session.rollback()
            await self._forget_identity()
            raise

    async def change_credentials(self, session: AsyncSession, email: str, password: str) -> None:
        """A new email and password: first in the provider, then the email here. Nothing changes if the email is
        someone else's."""
        self._email = email.strip().lower()
        await self._check(session)
        await self._authenticator.set_credentials(str(self._auth_id), self.email, password)
        await self.save(session)

    @contextlib.asynccontextmanager
    async def changing_credentials(self, session: AsyncSession, email: str, password: str,
                                   old_password: str) -> AsyncIterator[None]:
        """A new email and password, in the provider and here, all or none: the block saves and commits. Anything
        failing after the provider took them puts the old ones back there (the sessions may have ended by then).
        Nothing changes if the email is someone else's."""
        old_email, self._email = self.email, email.strip().lower()
        await self._check(session)
        await self._authenticator.replace_credentials(str(self._auth_id), self.email, password)
        try:
            await self._authenticator.end_sessions(str(self._auth_id))
            await self.save(session)
            yield
        except Exception:
            await session.rollback()
            self._email = old_email
            await self._restore_credentials(old_password)
            raise

    async def delete_with_identity(self, session: AsyncSession) -> None:
        """The user here, committed, then the identity in the provider: an identity left behind cannot log in without
        a user, and goes to the log to be deleted by hand."""
        await self.delete(session)
        await session.commit()
        if self._auth_id is not None:  # a doctor who never accepted the invite has none
            await self._forget_identity()

    async def log_in(self, session: AsyncSession, password: str) -> None:
        login = await self._authenticator.log_in(self.email, password)
        self._token = login['token']
        try:
            await self._identify(session, login)
        except exceptions.UserNotFound as exc:
            # An identity without a user cannot use the system: the session it opened is closed.
            await self.log_out()
            raise exceptions.InvalidCredentials('wrong email or password') from exc

    async def confirm_password(self, password: str) -> None:
        """The password is this user's: a login in the provider, and the session it opened closed at once; raises
        WrongCurrentPassword."""
        try:
            login = await self._authenticator.log_in(self.email, password)
        except exceptions.InvalidCredentials as exc:
            raise exceptions.WrongCurrentPassword('the current password does not match') from exc
        await self._authenticator.log_out(login['token'])

    async def authenticate(self, session: AsyncSession) -> None:
        """Who the token says. No session, or a session without a user, is 401."""
        if not self.token:
            raise exceptions.NotAuthenticated('log in to continue')
        try:
            await self._identify(session, await self._authenticator.whoami(self.token))
        except exceptions.UserNotFound as exc:
            raise exceptions.NotAuthenticated('log in to continue') from exc

    async def log_out(self) -> None:
        if not self.token:
            return
        try:
            await self._authenticator.log_out(self.token)
        except exceptions.AuthUnavailable:
            logger.warning('could not revoke a session in the identity provider', exc_info=True)

    async def _check(self, session: AsyncSession) -> None:
        found = await models.User.find_by_email(session, self.email)
        if found is not None and found.id != self.id:
            raise exceptions.EmailAlreadyRegistered(f'{self.email} is already registered')

    async def _identify(self, session: AsyncSession, identity: dict[str, Any]) -> None:
        """Becomes the user of that identity, keeping the session."""
        found = await self.create_with_auth_id(session, identity['auth_id'])
        found._token, found._expires_at = self.token, identity['expires_at']
        vars(self).update(vars(found))

    async def _restore_credentials(self, password: str) -> None:
        try:
            await self._authenticator.replace_credentials(str(self._auth_id), self.email, password)
        except exceptions.BusinessError:
            logger.exception('identity %s kept the new login, but this user did not: put it back by hand',
                             self._auth_id)

    async def _forget_identity(self) -> None:
        try:
            await self._authenticator.delete_identity(str(self._auth_id))
        except exceptions.AuthUnavailable:
            logger.error('orphan identity %s left in the provider: delete it by hand', self._auth_id, exc_info=True)

    @staticmethod
    def _hash(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    @property
    def _authenticator(self) -> Any:
        return services.AuthService.get_authenticator()

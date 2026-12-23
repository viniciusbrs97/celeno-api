import contextlib
from collections.abc import Iterator
from datetime import datetime
from typing import Any, Self

from app import exceptions
from app.core import config
from app.infrastructure import connections


class Authentication:
    """The identity provider (Ory Kratos) as the domain sees it, the only piece that knows a password exists. Each
    method goes through Kratos' steps and gives back the answer, or the business error it is: an identity is an
    `auth_id`, a session is a token, and swapping the provider is rewriting this class and its connections."""

    def __init__(self, public: connections.KratosPublicConnection, admin: connections.KratosAdminConnection):
        self._public = public
        self._admin = admin

    @classmethod
    def create_authenticator(cls) -> Self:
        return cls(connections.KratosPublicConnection.create(), connections.KratosAdminConnection.create())

    async def create_identity(self, email: str, password: str) -> str:
        """The new identity id; raises InvalidPassword, EmailAlreadyRegistered."""
        self._check_password(password)
        with self._translating({409: exceptions.EmailAlreadyRegistered(f'{email} is already registered')}):
            return await self._admin.create_identity(email, password)

    async def set_credentials(self, auth_id: str, email: str, password: str) -> None:
        """The identity's email and password, both replaced, and the sessions of the old ones ended (a new password
        is often because someone else knew the old one); raises InvalidPassword, UserNotFound,
        EmailAlreadyRegistered."""
        await self.replace_credentials(auth_id, email, password)
        await self.end_sessions(auth_id)

    async def replace_credentials(self, auth_id: str, email: str, password: str) -> None:
        """The identity's email and password, both replaced; the sessions go on. Raises InvalidPassword,
        UserNotFound, EmailAlreadyRegistered."""
        self._check_password(password)
        with self._translating({404: exceptions.UserNotFound(f'no identity {auth_id}'),
                                409: exceptions.EmailAlreadyRegistered(f'{email} is already registered')}):
            await self._admin.update_identity(auth_id, email, password)

    async def end_sessions(self, auth_id: str) -> None:
        """Every session of the identity; none is not an error."""
        try:
            with self._translating({404: exceptions.UserNotFound(f'no session of {auth_id}')}):
                await self._admin.delete_sessions(auth_id)
        except exceptions.UserNotFound:  # the identity has no session: Kratos answers 404
            pass

    async def delete_identity(self, auth_id: str) -> None:
        """An identity already gone is not an error."""
        try:
            with self._translating({404: exceptions.UserNotFound(f'no identity {auth_id}')}):
                await self._admin.delete_identity(auth_id)
        except exceptions.UserNotFound:
            pass

    async def log_in(self, email: str, password: str) -> dict[str, Any]:
        """{'token', 'auth_id', 'expires_at'} of a new session; raises InvalidCredentials. The same refusal for an
        unknown email and a wrong password, so it does not reveal who is registered."""
        with self._translating():
            flow_id = await self._public.start_flow('login')
        with self._translating({400: exceptions.InvalidCredentials('wrong email or password')}):
            answer = await self._public.continue_flow('login', flow_id, {'method': 'password', 'identifier': email,
                                                                         'password': password})
        return {'token': answer['session_token'], **self._session(answer['session'])}

    async def whoami(self, token: str) -> dict[str, Any]:
        """{'auth_id', 'expires_at'} of the session; raises NotAuthenticated."""
        nobody = exceptions.NotAuthenticated('log in to continue')
        with self._translating({401: nobody, 403: nobody}):  # no session, or one that needs a second factor
            return self._session(await self._public.find_session(token))

    async def log_out(self, token: str) -> None:
        """An unknown or expired session is already gone."""
        try:
            with self._translating(refused=exceptions.NotAuthenticated('no such session')):
                await self._public.end_session(token)
        except exceptions.NotAuthenticated:
            pass

    @contextlib.contextmanager
    def _translating(self, refusals: dict[int, exceptions.BusinessError] | None = None,
                     refused: exceptions.BusinessError | None = None) -> Iterator[None]:
        """refusals: by status; refused: any other 4xx. Everything else (down, or an answer we do not expect) is
        AuthUnavailable."""
        try:
            yield
        except (self._public.Error, self._admin.Error) as exc:
            error = (refusals or {}).get(exc.status)
            if error is None and exc.status is not None and exc.status < 500:
                error = refused
            raise error or exceptions.AuthUnavailable() from exc

    @staticmethod
    def _check_password(password: str) -> None:
        if len(password) < config.MIN_PASSWORD_LENGTH:
            raise exceptions.InvalidPassword(f'the password needs {config.MIN_PASSWORD_LENGTH} characters or more')

    @staticmethod
    def _session(session: dict[str, Any]) -> dict[str, Any]:
        return {'auth_id': session['identity']['id'], 'expires_at': datetime.fromisoformat(session['expires_at'])}

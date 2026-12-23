import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Self

from app import exceptions
from app.core import config


class Authentication:
    """The identity provider, the only piece that knows a password exists. The domain reaches it through
    `AuthService.get_authenticator()` and never learns who is behind it: an identity is an `auth_id`, a session is a
    token, and `users.auth_id` is the only link between the two worlds.

    ponytail: identities and sessions live in this process, so a restart logs everyone out and two workers do not
    share a session. Swapping in Ory Kratos, Auth0 or Cognito is rewriting this one class into a BaseConnection,
    with nothing above it changing.
    """

    _identities: dict[str, dict[str, Any]] = {}  # auth_id -> {email, salt, hash}
    _sessions: dict[str, dict[str, Any]] = {}  # token -> {auth_id, expires_at}

    @classmethod
    def create_authenticator(cls) -> Self:
        return cls()

    async def create_identity(self, email: str, password: str) -> str:
        """The identity id (auth_id) of a new identity; raises InvalidPassword."""
        self._check_password(password)
        auth_id = str(uuid.uuid4())
        salt = secrets.token_bytes(16)
        self._identities[auth_id] = {'email': self._key(email), 'salt': salt, 'hash': self._hash(password, salt)}
        return auth_id

    async def delete_identity(self, auth_id: str) -> None:
        identity = self._identities.pop(auth_id, None)
        if identity is None:
            return
        for token in [token for token, found in self._sessions.items() if found['auth_id'] == auth_id]:
            del self._sessions[token]

    async def log_in(self, email: str, password: str) -> dict[str, Any]:
        """A new session: {'token', 'auth_id', 'expires_at'}; raises InvalidCredentials. The same refusal for an
        unknown email and a wrong password, so it does not reveal who is registered."""
        auth_id = self._find(email)
        if auth_id is None or not self._matches(auth_id, password):
            raise exceptions.InvalidCredentials('wrong email or password')
        token = secrets.token_urlsafe(32)
        expires_at = datetime.now(UTC) + timedelta(seconds=config.SESSION_SECONDS)
        self._sessions[token] = {'auth_id': auth_id, 'expires_at': expires_at}
        return {'token': token, 'auth_id': auth_id, 'expires_at': expires_at}

    async def whoami(self, token: str) -> dict[str, Any]:
        """Whose session the token is: {'auth_id', 'expires_at'}; raises NotAuthenticated."""
        session = self._sessions.get(token)
        if session is None:
            raise exceptions.NotAuthenticated('log in to continue')
        if session['expires_at'] <= datetime.now(UTC):
            del self._sessions[token]
            raise exceptions.NotAuthenticated('log in to continue')
        return dict(session)

    async def log_out(self, token: str) -> None:
        self._sessions.pop(token, None)

    def _find(self, email: str) -> str | None:
        key = self._key(email)
        return next((auth_id for auth_id, found in self._identities.items() if found['email'] == key), None)

    def _matches(self, auth_id: str, password: str) -> bool:
        identity = self._identities[auth_id]
        return secrets.compare_digest(self._hash(password, identity['salt']), identity['hash'])

    @staticmethod
    def _key(email: str) -> str:
        return email.strip().lower()

    @staticmethod
    def _hash(password: str, salt: bytes) -> bytes:
        return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1)

    @staticmethod
    def _check_password(password: str) -> None:
        if len(password) < config.MIN_PASSWORD_LENGTH:
            raise exceptions.InvalidPassword(f'the password needs {config.MIN_PASSWORD_LENGTH} characters or more')

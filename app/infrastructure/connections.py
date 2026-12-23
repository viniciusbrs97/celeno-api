from typing import Any, Self

import httpx

from app.core import config


class BaseConnection:
    """HTTP connection to another service. Subclasses point base_url at the service and declare their own Error, so
    callers can catch one service's failures apart from another's. One call per method: a sequence of steps, or state
    between calls, belongs in the piece of the infrastructure that uses the connection (Authentication)."""

    class Error(Exception):
        """The service answered with an error (status) or could not be reached (status None)."""

        def __init__(self, status: int | None, body: dict[str, Any]):
            super().__init__(f'error {status}: {body}')
            self.status = status
            self.body = body

    timeout = 30
    headers: dict[str, str] = {}  # sent in every call

    @classmethod
    def create(cls) -> Self:
        return cls()

    @property
    def base_url(self) -> str:
        # Hook: each connection points to its service.
        raise NotImplementedError

    async def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return await self._send('GET', path, params=params)

    async def post(self, path: str, payload: dict[str, Any] | None = None) -> Any:
        return await self._send('POST', path, json=payload)

    async def put(self, path: str, payload: dict[str, Any] | None = None) -> Any:
        return await self._send('PUT', path, json=payload)

    async def delete(self, path: str) -> Any:
        return await self._send('DELETE', path)

    async def _send(self, method: str, path: str, **kwargs: Any) -> Any:
        """The JSON answer (None when empty); any failure becomes self.Error."""
        try:
            async with httpx.AsyncClient(base_url=self.base_url, headers=self.headers, timeout=self.timeout) as client:
                response = await client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise self.Error(None, {'message': str(exc)}) from exc
        if response.status_code >= 400:
            try:
                body = response.json()
            except ValueError:
                body = {'message': response.text}
            raise self.Error(response.status_code, body)
        return response.json() if response.content else None


class KratosPublicConnection(BaseConnection):
    """Ory Kratos public API, through its "api" (native) flows: the browser never talks to Kratos. One call per method;
    the steps are Authentication's."""

    class Error(BaseConnection.Error):
        pass

    base_url = config.KRATOS_PUBLIC_URL
    # Without it Kratos treats some flows as a browser's and answers with redirects.
    headers = {'Accept': 'application/json'}

    async def start_flow(self, kind: str) -> str:
        """kind: login. Returns the flow id."""
        return (await self.get(f'/self-service/{kind}/api'))['id']

    async def continue_flow(self, kind: str, flow_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        return await self._send('POST', f'/self-service/{kind}?flow={flow_id}', json=payload)

    async def find_session(self, token: str) -> dict[str, Any]:
        return await self._send('GET', '/sessions/whoami', headers={'X-Session-Token': token})

    async def end_session(self, token: str) -> None:
        await self._send('DELETE', '/self-service/logout/api', json={'session_token': token})


class KratosAdminConnection(BaseConnection):
    """Ory Kratos admin API: identities. Listens on localhost only, never exposed."""

    class Error(BaseConnection.Error):
        pass

    base_url = config.KRATOS_ADMIN_URL

    async def create_identity(self, email: str, password: str) -> str:
        identity = await self.post('/admin/identities', {
            'schema_id': 'default',
            'traits': {'email': email},
            'credentials': {'password': {'config': {'password': password}}},
        })
        return identity['id']

    async def update_identity(self, auth_id: str, email: str, password: str) -> None:
        """The whole identity again: the email and a new password."""
        await self.put(f'/admin/identities/{auth_id}', {
            'schema_id': 'default',
            'state': 'active',
            'traits': {'email': email},
            'credentials': {'password': {'config': {'password': password}}},
        })

    async def delete_identity(self, auth_id: str) -> None:
        await self.delete(f'/admin/identities/{auth_id}')

    async def delete_sessions(self, auth_id: str) -> None:
        """Every session of the identity ends."""
        await self.delete(f'/admin/identities/{auth_id}/sessions')

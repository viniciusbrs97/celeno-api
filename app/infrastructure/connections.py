from typing import Any, Self

import httpx

from app import exceptions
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


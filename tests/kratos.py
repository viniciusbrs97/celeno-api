"""Ory Kratos in memory, on httpx's transport: the real Authentication runs against it."""
import json
import uuid

import httpx


class FakeKratos:
    """The "api" flows and the admin identities of Kratos: identities by email, sessions by token, every call
    (method, path)."""

    def __init__(self):
        self.identities: dict[str, dict] = {}  # email -> {'id', 'password'}
        self.sessions: dict[str, str] = {}  # token -> identity id
        self.calls: list[tuple[str, str]] = []
        self.down = False
        self.next_id: str | None = None  # the id the next created identity gets
        self.fail_on: tuple[str, str] | None = None  # (method, path start) answered with 500

    def add(self, email: str, password: str = 'segredo123', auth_id: str | None = None) -> str:
        self.identities[email] = {'id': auth_id or str(uuid.uuid4()), 'password': password}
        return self.identities[email]['id']

    def session_for(self, auth_id: str) -> str:
        token = f'ory_st_{uuid.uuid4().hex}'
        self.sessions[token] = auth_id
        return token

    def answer(self, request: httpx.Request) -> httpx.Response:
        if self.down:
            raise httpx.ConnectError('connection refused', request=request)
        method, path = request.method, request.url.path
        self.calls.append((method, path))
        if self.fail_on and method == self.fail_on[0] and path.startswith(self.fail_on[1]):
            return httpx.Response(500, json={})
        body = json.loads(request.content) if request.content else {}
        token = request.headers.get('x-session-token')
        expires = '2030-01-01T00:00:00.123456789Z'
        if (method, path) == ('POST', '/admin/identities'):
            email = body['traits']['email']
            if email in self.identities:
                return httpx.Response(409, json={})
            password = body['credentials']['password']['config']['password']
            return httpx.Response(201, json={'id': self.add(email, password, auth_id=self.next_id)})
        if method == 'DELETE' and path.endswith('/sessions'):  # 404 also when it has none, as the real one
            auth_id = path.split('/')[3]
            if auth_id not in self.sessions.values():
                return httpx.Response(404, json={})
            self.sessions = {token: found for token, found in self.sessions.items() if found != auth_id}
            return httpx.Response(204)
        if path.startswith('/admin/identities/'):
            auth_id = path.rsplit('/', 1)[-1]
            email = next((email for email, found in self.identities.items() if found['id'] == auth_id), None)
            if email is None:
                return httpx.Response(404, json={})
            del self.identities[email]
            if method == 'DELETE':
                self.sessions = {token: found for token, found in self.sessions.items() if found != auth_id}
                return httpx.Response(204)
            password = body['credentials']['password']['config']['password']
            self.add(body['traits']['email'], password, auth_id=auth_id)
            return httpx.Response(200, json={'id': auth_id})
        if method == 'GET' and path.endswith('/api'):  # a new flow
            return httpx.Response(200, json={'id': f'{path.split("/")[2]}-flow'})
        if path == '/self-service/login':
            identity = self.identities.get(body['identifier'])
            if identity is None or identity['password'] != body['password']:
                return httpx.Response(400, json={'ui': {'messages': [{'id': 4000006, 'type': 'error'}]}})
            return httpx.Response(200, json={'session_token': self.session_for(identity['id']),
                                             'session': {'expires_at': expires, 'identity': {'id': identity['id']}}})
        if path == '/self-service/logout/api':
            known = self.sessions.pop(body['session_token'], None)
            return httpx.Response(204) if known else httpx.Response(403, json={})
        if path == '/sessions/whoami':
            if token not in self.sessions:
                return httpx.Response(401, json={})
            return httpx.Response(200, json={'expires_at': expires, 'identity': {'id': self.sessions[token]}})
        return httpx.Response(404, json={})

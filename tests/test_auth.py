"""Signing up, logging in and the session cookie: the front never sees the identity provider's token."""
import pytest

from app.core import config

pytestmark = pytest.mark.anyio

SIGN_UP = {'name': 'Rafael Lima', 'email': 'rafael@example.com', 'password': 'segredo123'}


async def test_signing_up_then_logging_in_sets_the_session_cookie(anonymous_client):
    created = await anonymous_client.post('/users', json=SIGN_UP)
    assert created.status_code == 201
    assert created.json()['email'] == 'rafael@example.com'

    answer = await anonymous_client.post('/auth/login', json={'email': SIGN_UP['email'],
                                                              'password': SIGN_UP['password']})
    assert answer.status_code == 200
    assert answer.json()['name'] == 'Rafael Lima'
    assert config.SESSION_COOKIE in answer.cookies

    assert (await anonymous_client.get('/users/me')).json()['email'] == 'rafael@example.com'


async def test_the_same_email_is_not_registered_twice(anonymous_client):
    await anonymous_client.post('/users', json=SIGN_UP)
    answer = await anonymous_client.post('/users', json={**SIGN_UP, 'email': 'RAFAEL@example.com'})
    assert answer.status_code == 409
    assert answer.json()['errorCode'] == 'email-already-registered'


async def test_a_short_password_is_refused_by_the_provider_policy(anonymous_client):
    answer = await anonymous_client.post('/users', json={**SIGN_UP, 'password': '123'})
    assert answer.status_code == 422
    assert answer.json()['errorCode'] == 'invalid-password'


async def test_a_wrong_password_says_the_same_as_an_unknown_email(anonymous_client):
    await anonymous_client.post('/users', json=SIGN_UP)
    wrong = await anonymous_client.post('/auth/login', json={'email': SIGN_UP['email'], 'password': 'outra-senha'})
    unknown = await anonymous_client.post('/auth/login', json={'email': 'ninguem@example.com', 'password': 'seja'})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


async def test_logging_out_drops_the_session(anonymous_client):
    await anonymous_client.post('/users', json=SIGN_UP)
    await anonymous_client.post('/auth/login', json={'email': SIGN_UP['email'], 'password': SIGN_UP['password']})
    assert (await anonymous_client.post('/auth/logout')).status_code == 204
    assert (await anonymous_client.get('/users/me')).status_code == 401


async def test_the_service_token_is_not_a_session(anonymous_client):
    answer = await anonymous_client.get('/customers', headers={'Authorization': f'Bearer {config.SERVICE_TOKEN}'})
    assert answer.status_code == 401

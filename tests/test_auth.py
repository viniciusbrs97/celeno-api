"""Logging in and out against a fake Kratos, and the session cookie: the front never sees the provider's token."""
import pytest

from app.core import config
from tests import conftest

pytestmark = pytest.mark.anyio

DOCTOR = {'email': 'doctor@example.com', 'password': conftest.DOCTOR_PASSWORD}


async def test_log_in_sets_an_http_only_strict_cookie_and_identifies_the_user(anonymous_client, doctor):
    answer = await anonymous_client.post('/auth/login', json=DOCTOR)
    assert answer.status_code == 200, answer.text
    cookie = answer.headers['set-cookie']
    assert config.SESSION_COOKIE in cookie and 'HttpOnly' in cookie and 'SameSite=strict' in cookie
    me = (await anonymous_client.get('/users/me')).json()
    assert me['email'] == 'doctor@example.com' and me['role'] == 'doctor'


async def test_a_wrong_password_says_the_same_as_an_unknown_email(anonymous_client, doctor):
    wrong = await anonymous_client.post('/auth/login', json={**DOCTOR, 'password': 'outra-senha'})
    unknown = await anonymous_client.post('/auth/login', json={'email': 'ninguem@example.com', 'password': 'seja'})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


async def test_logging_out_drops_the_session(anonymous_client, doctor):
    await anonymous_client.post('/auth/login', json=DOCTOR)
    assert (await anonymous_client.post('/auth/logout')).status_code == 204
    assert (await anonymous_client.get('/users/me')).status_code == 401


async def test_kratos_down_is_a_502(anonymous_client, doctor, kratos):
    kratos.down = True
    answer = await anonymous_client.post('/auth/login', json=DOCTOR)
    assert answer.status_code == 502
    assert answer.json()['errorCode'] == 'auth-unavailable'


async def test_an_identity_without_a_user_cannot_log_in(anonymous_client, kratos):
    kratos.add('ghost@example.com')
    answer = await anonymous_client.post('/auth/login', json={'email': 'ghost@example.com', 'password': 'segredo123'})
    assert answer.status_code == 401
    assert answer.json()['errorCode'] == 'invalid-credentials'


async def test_the_service_token_is_not_a_session(anonymous_client):
    answer = await anonymous_client.get('/users/me', headers={'Authorization': f'Bearer {config.SERVICE_TOKEN}'})
    assert answer.status_code == 401


async def test_there_is_no_open_sign_up(anonymous_client):
    answer = await anonymous_client.post('/users', json={'name': 'Ana', 'email': 'ana@example.com',
                                                         'password': 'segredo123'})
    assert answer.status_code in (404, 405)

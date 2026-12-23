"""The invite: a one-time link the doctor sends by WhatsApp; the patient consents and sets a password, and a new link
changes them."""
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from app.core import config

pytestmark = pytest.mark.anyio

ACCEPT = {'password': 'segredo123', 'consent': True}
MARIA = {'name': 'Maria Souza', 'email': 'Maria@Example.com', 'heightM': 1.65}


async def invite(api, patient) -> str:
    """The token of a new invite."""
    answer = await api.post(f'/patients/{patient}/invite')
    assert answer.status_code == 200, answer.text
    return answer.json()['link'].rsplit('/', 1)[-1]


async def accept(api, token, **changes):
    """As a visitor: whatever session the client had is not sent."""
    api.cookies.clear()
    return await api.post(f'/invites/{token}/accept', json={**ACCEPT, **changes})


async def test_the_invite_link_goes_to_the_front_and_lasts_7_days(client, session, patient):
    answer = (await client.post(f'/patients/{patient}/invite')).json()
    assert answer['link'].startswith(config.FRONT_URL + '/convite/')
    expires_at = datetime.fromisoformat(answer['expiresAt'])
    assert abs(expires_at - (datetime.now(UTC) + timedelta(days=7))) < timedelta(minutes=1)
    stored = await session.scalar(text('select invite_token_hash from patients'))
    assert stored and stored != answer['link'].rsplit('/', 1)[-1]


async def test_an_invite_needs_an_email(client, patient):
    await client.put(f'/patients/{patient}', json={**MARIA, 'email': None})
    answer = await client.post(f'/patients/{patient}/invite')
    assert answer.status_code == 422
    assert answer.json()['errorCode'] == 'patient-email-missing'


async def test_an_email_of_someone_else_is_refused(client, patient):
    await client.put(f'/patients/{patient}', json={**MARIA, 'email': 'doctor@example.com'})
    answer = await client.post(f'/patients/{patient}/invite')
    assert answer.status_code == 409
    assert answer.json()['errorCode'] == 'email-already-registered'


async def test_the_invite_page_shows_only_the_first_name(client, patient):
    token = await invite(client, patient)
    answer = await client.get(f'/invites/{token}')
    assert answer.status_code == 200
    assert answer.json() == {'firstName': 'Maria'}


async def test_accepting_creates_the_access_and_logs_in(log_in_as, session, kratos, doctor, patient):
    api = log_in_as(doctor)
    accepted = await accept(api, await invite(api, patient))
    assert accepted.status_code == 200, accepted.text
    assert config.SESSION_COOKIE in accepted.cookies
    me = (await api.get('/users/me')).json()
    assert me['role'] == 'patient' and me['patientId'] == patient
    assert await session.scalar(text('select consented_at from patients')) is not None
    assert 'maria@example.com' in kratos.identities
    assert (await api.post('/auth/logout')).status_code == 204
    again = await api.post('/auth/login', json={'email': 'maria@example.com', 'password': 'segredo123'})
    assert again.status_code == 200


async def test_a_used_link_is_not_found_again(log_in_as, doctor, patient):
    api = log_in_as(doctor)
    token = await invite(api, patient)
    assert (await accept(api, token)).status_code == 200
    again = await accept(api, token)
    assert again.status_code == 404
    assert again.json()['errorCode'] == 'invite-not-found'


async def test_an_expired_or_unknown_link_is_not_found(client, session, patient):
    token = await invite(client, patient)
    await session.execute(text("update patients set invite_expires_at = now() - interval '1 minute'"))
    await session.commit()
    expired = await client.get(f'/invites/{token}')
    unknown = await client.get('/invites/not-a-token')
    assert expired.status_code == unknown.status_code == 404
    assert expired.json() == unknown.json()


async def test_consent_is_required(client, patient):
    token = await invite(client, patient)
    assert (await accept(client, token, consent=False)).status_code == 422
    assert (await client.post(f'/invites/{token}/accept', json={'password': 'segredo123'})).status_code == 422


async def test_a_short_password_is_refused_and_the_link_still_works(client, patient):
    token = await invite(client, patient)
    refused = await accept(client, token, password='1234567')
    assert refused.status_code == 422
    assert refused.json()['errorCode'] == 'invalid-password'
    assert (await client.get(f'/invites/{token}')).status_code == 200


async def test_a_new_link_changes_the_password_and_the_email(log_in_as, session, doctor, patient):
    api = log_in_as(doctor)
    await accept(api, await invite(api, patient))
    user_id = await session.scalar(text('select user_id from patients'))
    api = log_in_as(doctor)
    await api.put(f'/patients/{patient}', json={**MARIA, 'email': 'maria.souza@example.com'})
    assert (await accept(api, await invite(api, patient), password='outra-senha-1')).status_code == 200
    new = await api.post('/auth/login', json={'email': 'maria.souza@example.com', 'password': 'outra-senha-1'})
    assert new.status_code == 200
    old = await api.post('/auth/login', json={'email': 'maria@example.com', 'password': 'segredo123'})
    assert old.status_code == 401
    assert await session.scalar(text('select user_id from patients')) == user_id
    assert await session.scalar(text('select email from users where id = :id'), {'id': user_id}) == \
        'maria.souza@example.com'


async def test_a_new_link_ends_the_old_sessions(log_in_as, doctor, patient):
    """A new password is often because someone else knew the old one: their session ends too."""
    api = log_in_as(doctor)
    await accept(api, await invite(api, patient))
    old_session = api.cookies[config.SESSION_COOKIE]
    api = log_in_as(doctor)
    assert (await accept(api, await invite(api, patient), password='outra-senha-1')).status_code == 200
    assert (await api.get('/users/me')).status_code == 200
    api.cookies.clear()
    api.cookies.set(config.SESSION_COOKIE, old_session)
    assert (await api.get('/users/me')).status_code == 401


async def test_a_new_invite_replaces_the_old_one(client, patient):
    first = await invite(client, patient)
    await invite(client, patient)
    assert (await client.get(f'/invites/{first}')).status_code == 404


async def test_deleting_the_patient_deletes_the_user_and_the_identity(log_in_as, session, kratos, doctor, patient):
    api = log_in_as(doctor)
    await accept(api, await invite(api, patient))
    user_id = await session.scalar(text('select user_id from patients'))
    auth_id = kratos.identities['maria@example.com']['id']
    api = log_in_as(doctor)
    assert (await api.delete(f'/patients/{patient}', params={'confirmed': 'true'})).status_code == 204
    assert await session.scalar(text('select count(*) from users where id = :id'), {'id': user_id}) == 0
    assert ('DELETE', f'/admin/identities/{auth_id}') in kratos.calls


async def test_kratos_down_on_accept_keeps_the_link(client, kratos, patient):
    token = await invite(client, patient)
    kratos.down = True
    down = await accept(client, token)
    assert down.status_code == 502
    assert down.json()['errorCode'] == 'auth-unavailable'
    kratos.down = False
    assert (await accept(client, token)).status_code == 200

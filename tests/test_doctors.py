"""The doctors, registered by the admin with a one-time link: the doctor sets their own password, and a new link changes
it."""
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from app.core import config
from tests import conftest

pytestmark = pytest.mark.anyio

ANA = {'name': 'Dra. Ana Souza', 'email': 'ana@example.com'}


async def register(api, **changes) -> dict:
    answer = await api.post('/doctors', json={**ANA, **changes})
    assert answer.status_code == 201, answer.text
    return answer.json()


def token_of(link: str) -> str:
    return link.rsplit('/', 1)[-1]


async def accept(api, token, password='segredo123'):
    """As a visitor: whatever session the client had is not sent."""
    api.cookies.clear()
    return await api.post(f'/doctor-invites/{token}', json={'password': password})


async def test_registering_a_doctor_gives_a_link_for_7_days(log_in_as, session, admin):
    answer = await log_in_as(admin).post('/doctors', json=ANA)
    assert answer.status_code == 201, answer.text
    body = answer.json()
    assert body['link'].startswith(f'{config.FRONT_URL}/convite-medico/')
    expires_at = datetime.fromisoformat(body['expiresAt'])
    now = datetime.now(UTC)
    assert now + timedelta(days=7, minutes=-1) < expires_at <= now + timedelta(days=7)
    assert body['doctor'] == {'id': body['doctor']['id'], 'name': 'Dra. Ana Souza', 'email': 'ana@example.com',
                              'status': 'pending', 'inviteExpiresAt': body['expiresAt']}
    stored = await session.scalar(text("select invite_token_hash from users where email = 'ana@example.com'"))
    assert stored and stored != token_of(body['link'])


async def test_registering_a_doctor_trims_the_email_and_refuses_a_taken_one(log_in_as, admin):
    api = log_in_as(admin)
    assert (await register(api, email=' Ana@Example.com '))['doctor']['email'] == 'ana@example.com'
    for taken in ('ANA@example.com', 'admin@example.com'):
        answer = await api.post('/doctors', json={**ANA, 'email': taken})
        assert answer.status_code == 409, taken
        assert answer.json()['errorCode'] == 'email-already-registered'


async def test_the_list_shows_pending_expired_and_active(log_in_as, session, admin, doctor, patient_user):
    api = log_in_as(admin)
    await register(api, name='Bia Lima', email='bia@example.com')
    await register(api, name='Caio Reis', email='caio@example.com')
    await session.execute(text("update users set invite_expires_at = now() - interval '1 minute' "
                               "where email = 'caio@example.com'"))
    await session.commit()
    listed = (await api.get('/doctors')).json()
    assert [(found['name'], found['status']) for found in listed] == \
        [('Bia Lima', 'pending'), ('Caio Reis', 'expired'), ('Dra. Check', 'active')]
    assert listed[2]['inviteExpiresAt'] is None


async def test_accepting_creates_the_access_and_logs_in(log_in_as, kratos, admin):
    token = token_of((await register(log_in_as(admin)))['link'])
    api = log_in_as(admin)
    api.cookies.clear()
    assert (await api.get(f'/doctor-invites/{token}')).json() == {'shortName': 'Dra. Ana'}
    accepted = await accept(api, token)
    assert accepted.status_code == 200, accepted.text
    assert config.SESSION_COOKIE in accepted.cookies
    assert (await api.get('/users/me')).json()['role'] == 'doctor'
    assert 'ana@example.com' in kratos.identities
    listed = (await log_in_as(admin).get('/doctors')).json()
    assert [(found['status'], found['inviteExpiresAt']) for found in listed] == [('active', None)]
    again = await accept(api, token)
    assert again.status_code == 404 and again.json()['errorCode'] == 'invite-not-found'


async def test_a_pending_doctor_cannot_log_in(log_in_as, admin):
    api = log_in_as(admin)
    await register(api)
    api.cookies.clear()
    answer = await api.post('/auth/login', json={'email': 'ana@example.com', 'password': 'segredo123'})
    assert answer.status_code == 401 and answer.json()['errorCode'] == 'invalid-credentials'


async def test_a_new_doctor_link_replaces_the_old_one(log_in_as, admin):
    api = log_in_as(admin)
    registered = await register(api)
    old = token_of(registered['link'])
    new = token_of((await api.post(f"/doctors/{registered['doctor']['id']}/invite")).json()['link'])
    assert (await accept(api, old)).status_code == 404
    assert (await accept(api, new)).status_code == 200


async def test_a_new_link_for_an_active_doctor_changes_the_password_and_ends_the_sessions(log_in_as, admin, doctor):
    old_session = log_in_as(doctor).cookies[config.SESSION_COOKIE]
    api = log_in_as(admin)
    answer = await api.post(f'/doctors/{doctor.id}/invite')
    assert answer.status_code == 200, answer.text
    assert (await accept(api, token_of(answer.json()['link']), 'senha-nova-1')).status_code == 200
    api.cookies.clear()
    api.cookies.set(config.SESSION_COOKIE, old_session)
    assert (await api.get('/users/me')).status_code == 401
    api.cookies.clear()
    log_in = {'email': 'doctor@example.com'}
    assert (await api.post('/auth/login', json={**log_in, 'password': 'senha-nova-1'})).status_code == 200
    api.cookies.clear()
    assert (await api.post('/auth/login', json={**log_in, 'password': conftest.DOCTOR_PASSWORD})).status_code == 401


async def test_a_short_password_is_refused_and_the_link_still_works(log_in_as, admin):
    api = log_in_as(admin)
    token = token_of((await register(api))['link'])
    short = await accept(api, token, 'curta')
    assert short.status_code == 422 and short.json()['errorCode'] == 'invalid-password'
    assert (await accept(api, token)).status_code == 200


async def test_kratos_down_on_accept_keeps_the_link(log_in_as, kratos, admin):
    api = log_in_as(admin)
    token = token_of((await register(api))['link'])
    kratos.down = True
    down = await accept(api, token)
    assert down.status_code == 502 and down.json()['errorCode'] == 'auth-unavailable'
    kratos.down = False
    assert [found['status'] for found in (await log_in_as(admin).get('/doctors')).json()] == ['pending']
    assert (await accept(api, token)).status_code == 200


async def test_removing_a_doctor_without_patients(log_in_as, session, kratos, admin, other_doctor):
    auth_id = str(other_doctor.auth_id)
    api = log_in_as(admin)
    assert (await api.delete(f'/doctors/{other_doctor.id}')).status_code == 204
    assert ('DELETE', f'/admin/identities/{auth_id}') in kratos.calls
    assert (await api.get('/doctors')).json() == []


async def test_removing_a_pending_doctor_needs_no_identity(log_in_as, kratos, admin):
    api = log_in_as(admin)
    registered = await register(api)
    assert (await api.delete(f"/doctors/{registered['doctor']['id']}")).status_code == 204
    assert not [call for call in kratos.calls if call[0] == 'DELETE']
    await register(api)  # the email is free again


async def test_a_doctor_with_patients_cannot_be_removed(log_in_as, admin, doctor, patient):
    answer = await log_in_as(admin).delete(f'/doctors/{doctor.id}')
    assert answer.status_code == 409
    assert answer.json()['errorCode'] == 'doctor-has-patients' and answer.json()['patients'] == 1


async def test_an_id_that_is_not_a_doctor_is_not_found(log_in_as, admin, patient_user):
    api = log_in_as(admin)
    for user_id in (admin.id, patient_user.id, uuid.uuid4()):
        for answer in (await api.post(f'/doctors/{user_id}/invite'), await api.delete(f'/doctors/{user_id}')):
            assert answer.status_code == 404, user_id
            assert answer.json()['errorCode'] == 'doctor-not-found'


async def test_only_the_admin_manages_doctors(log_in_as, doctor, patient_user):
    for who in (doctor, patient_user):
        answer = await log_in_as(who).get('/doctors')
        assert answer.status_code == 403 and answer.json()['errorCode'] == 'not-allowed'


async def test_an_unknown_or_expired_doctor_link_is_not_found(log_in_as, session, admin):
    api = log_in_as(admin)
    expired = token_of((await register(api))['link'])
    await session.execute(text("update users set invite_expires_at = now() - interval '1 minute'"))
    await session.commit()
    api.cookies.clear()
    for token in ('inventado', expired):
        assert (await api.get(f'/doctor-invites/{token}')).status_code == 404
        answer = await accept(api, token)
        assert answer.status_code == 404 and answer.json()['errorCode'] == 'invite-not-found'

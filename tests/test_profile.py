"""The profile: each user changes their own name, email and password, always with the current password. A patient's
name is their record's, which only their doctor changes."""
import pytest
from sqlalchemy import text

from app import exceptions
from app.core import config
from app.domain.clinic import patients
from app.infrastructure import auth
from tests import conftest

pytestmark = pytest.mark.anyio

DOCTOR = {'name': 'Dra. Check', 'email': 'doctor@example.com', 'currentPassword': conftest.DOCTOR_PASSWORD,
          'newPassword': None}


async def edit(api, **changes):
    return await api.put('/users/me', json={**DOCTOR, **changes})


def identity_puts(kratos) -> list:
    return [call for call in kratos.calls if call[0] == 'PUT' and call[1].startswith('/admin/identities/')]


async def test_the_doctor_changes_her_name_without_touching_the_login(log_in_as, kratos, doctor):
    api = log_in_as(doctor)
    edited = await edit(api, name='Dra. Ana')
    assert edited.status_code == 200, edited.text
    assert edited.json()['name'] == 'Dra. Ana'
    assert identity_puts(kratos) == []
    me = await api.get('/users/me')
    assert me.status_code == 200 and me.json()['name'] == 'Dra. Ana'


async def test_changing_the_email_and_password_keeps_her_logged_in(log_in_as, doctor):
    api = log_in_as(doctor)
    edited = await edit(api, email='Ana@Example.com', newPassword='nova-senha-1')
    assert edited.status_code == 200, edited.text
    assert edited.json()['email'] == 'ana@example.com'
    assert (await api.get('/users/me')).status_code == 200
    api.cookies.clear()
    assert (await api.post('/auth/login', json={'email': 'ana@example.com', 'password': 'nova-senha-1'})).status_code \
        == 200
    old = await api.post('/auth/login', json={'email': 'doctor@example.com', 'password': conftest.DOCTOR_PASSWORD})
    assert old.status_code == 401


async def test_the_other_sessions_end(log_in_as, kratos, doctor):
    other_session = kratos.session_for(str(doctor.auth_id))
    api = log_in_as(doctor)
    assert (await edit(api, newPassword='nova-senha-1')).status_code == 200
    api.cookies.clear()
    api.cookies.set(config.SESSION_COOKIE, other_session)
    assert (await api.get('/users/me')).status_code == 401


async def test_the_check_session_is_closed_and_not_recorded(log_in_as, session, kratos, doctor):
    api = log_in_as(doctor)
    sessions = list(kratos.sessions.values()).count(str(doctor.auth_id))
    accesses = await session.scalar(text('select count(*) from accesses'))
    assert (await edit(api, name='Dra. Ana')).status_code == 200
    assert list(kratos.sessions.values()).count(str(doctor.auth_id)) == sessions
    assert await session.scalar(text('select count(*) from accesses')) == accesses


async def test_a_wrong_current_password_changes_nothing(log_in_as, session, kratos, doctor):
    answer = await edit(log_in_as(doctor), name='Dra. Ana', currentPassword='errada-123')
    assert answer.status_code == 403
    assert answer.json()['errorCode'] == 'wrong-current-password'
    assert await session.scalar(text('select name from users')) == 'Dra. Check'
    assert identity_puts(kratos) == []


async def test_an_email_of_someone_else_is_refused(log_in_as, kratos, doctor, other_doctor):
    answer = await edit(log_in_as(doctor), email='other@example.com')
    assert answer.status_code == 409
    assert answer.json()['errorCode'] == 'email-already-registered'
    assert identity_puts(kratos) == []


async def test_a_short_new_password_is_refused(log_in_as, doctor):
    answer = await edit(log_in_as(doctor), newPassword='curta')
    assert answer.status_code == 422
    assert answer.json()['errorCode'] == 'invalid-password'


async def test_the_patient_changes_their_email_and_the_record_follows(log_in_as, session, patient, patient_user):
    edited = await log_in_as(patient_user).put('/users/me', json={
        'name': 'Maria Souza', 'email': 'maria.nova@example.com', 'currentPassword': 'segredo123'})
    assert edited.status_code == 200, edited.text
    assert edited.json()['patientId'] == patient
    assert await session.scalar(text('select email from patients')) == 'maria.nova@example.com'


async def test_the_patient_cannot_change_their_name(log_in_as, session, patient_user):
    answer = await log_in_as(patient_user).put('/users/me', json={
        'name': 'Outra Pessoa', 'email': 'maria@example.com', 'currentPassword': 'segredo123'})
    assert answer.status_code == 403
    assert answer.json()['errorCode'] == 'not-allowed'
    assert await session.scalar(text('select name from users where id = :id'), {'id': patient_user.id}) == \
        'Maria Souza'


async def test_the_same_email_in_capitals_is_not_a_change(log_in_as, kratos, doctor):
    api = log_in_as(doctor)
    assert (await edit(api, email='DOCTOR@Example.com')).status_code == 200
    assert identity_puts(kratos) == []
    assert (await api.get('/users/me')).status_code == 200


async def test_a_provider_failure_mid_change_changes_nothing(log_in_as, session, kratos, doctor):
    kratos.fail_on = ('PUT', '/admin/identities/')
    answer = await edit(log_in_as(doctor), name='Dra. Ana', email='ana@example.com')
    assert answer.status_code == 502
    assert answer.json()['errorCode'] == 'auth-unavailable'
    assert (await session.execute(text('select name, email from users'))).one() == ('Dra. Check', 'doctor@example.com')


async def test_the_doctor_sets_her_specialty(log_in_as, doctor):
    api = log_in_as(doctor)
    edited = await edit(api, specialty=' Medicina de Família ')
    assert edited.status_code == 200, edited.text
    assert edited.json()['specialty'] == 'Medicina de Família'
    assert (await api.get('/users/me')).json()['specialty'] == 'Medicina de Família'


async def test_an_empty_specialty_is_none(log_in_as, doctor):
    api = log_in_as(doctor)
    await edit(api, specialty='Medicina de Família')
    edited = await edit(api, specialty='  ')
    assert edited.status_code == 200, edited.text
    assert edited.json()['specialty'] is None


async def test_the_patient_sees_their_doctors_line(log_in_as, doctor, patient_user):
    await edit(log_in_as(doctor), specialty='Medicina de Família')
    me = await log_in_as(patient_user).get('/users/me')
    assert me.json()['doctor'] == {'name': 'Dra. Check', 'specialty': 'Medicina de Família'}


async def test_the_patient_cannot_set_a_specialty(log_in_as, patient_user):
    answer = await log_in_as(patient_user).put('/users/me', json={
        'name': 'Maria Souza', 'email': 'maria@example.com', 'currentPassword': 'segredo123',
        'specialty': 'Cardiologia'})
    assert answer.status_code == 403
    assert answer.json()['errorCode'] == 'not-allowed'


# Failures after the provider took the new login: the provider and our database never disagree, and a save that
# went through never answers as an error.

async def test_a_failure_ending_the_sessions_restores_the_old_login(log_in_as, session, kratos, doctor):
    api = log_in_as(doctor)
    kratos.fail_on = ('DELETE', '/admin/identities/')
    answer = await edit(api, email='ana@example.com', newPassword='nova-senha-1')
    kratos.fail_on = None
    assert answer.status_code == 502
    assert await session.scalar(text('select email from users')) == 'doctor@example.com'
    assert (await api.get('/users/me')).status_code == 200
    api.cookies.clear()
    old = await api.post('/auth/login', json={'email': 'doctor@example.com', 'password': conftest.DOCTOR_PASSWORD})
    assert old.status_code == 200


async def test_a_later_failure_restores_the_old_login(log_in_as, session, kratos, patient_user, monkeypatch):
    api = log_in_as(patient_user)
    save = patients.PatientEntity.save

    async def broken(*args):
        raise RuntimeError('the database went away')

    monkeypatch.setattr(patients.PatientEntity, 'save', broken)
    with pytest.raises(RuntimeError):
        await api.put('/users/me', json={'name': 'Maria Souza', 'email': 'maria.nova@example.com',
                                         'currentPassword': 'segredo123', 'newPassword': 'nova-senha-1'})
    monkeypatch.setattr(patients.PatientEntity, 'save', save)  # not undo(): that also undoes the fake provider
    assert await session.scalar(text('select email from users where id = :id'), {'id': patient_user.id}) == \
        'maria@example.com'
    api.cookies.clear()
    old = await api.post('/auth/login', json={'email': 'maria@example.com', 'password': 'segredo123'})
    assert old.status_code == 200


async def test_a_failed_new_session_still_saves(log_in_as, session, doctor, monkeypatch):
    api = log_in_as(doctor)
    log_in, calls = auth.Authentication.log_in, []

    async def flaky(self, email, password):
        calls.append(email)
        if len(calls) == 2:  # the first checks the current password; the second opens the new session
            raise exceptions.AuthUnavailable()
        return await log_in(self, email, password)

    monkeypatch.setattr(auth.Authentication, 'log_in', flaky)
    answer = await edit(api, email='ana@example.com', newPassword='nova-senha-1')
    assert answer.status_code == 200, answer.text
    assert answer.json()['email'] == 'ana@example.com'
    assert 'set-cookie' not in answer.headers
    assert await session.scalar(text('select email from users')) == 'ana@example.com'

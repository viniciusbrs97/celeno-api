"""The accounts: the doctor's, made by our command, and what the identity provider is asked on the way."""
import pytest

from app import exceptions, models
from app.domain import reception
from app.infrastructure import auth

pytestmark = pytest.mark.anyio


async def test_create_doctor_makes_a_doctor_with_an_identity(session, kratos):
    doctor = await reception.User.create().create_doctor(session, 'Dra. Ana', 'Ana@Example.com', 'segredo123')
    assert doctor['role'] == 'doctor' and doctor['email'] == 'ana@example.com'
    assert (await models.User.find_by_email(session, 'ana@example.com')).role == 'doctor'
    assert 'ana@example.com' in kratos.identities


async def test_the_local_user_is_a_doctor(session):
    await reception.User.create().create_local_user(session, 'local@example.com', 'segredo123')
    assert (await models.User.find_by_email(session, 'local@example.com')).role == 'doctor'


async def test_a_short_password_is_refused_before_kratos(kratos):
    with pytest.raises(exceptions.InvalidPassword):
        await auth.Authentication.create_authenticator().create_identity('x@example.com', '1234567')
    assert kratos.calls == []


async def test_set_credentials_changes_email_and_password(kratos):
    auth_id = kratos.add('a@example.com', 'senha-antiga')
    authenticator = auth.Authentication.create_authenticator()
    await authenticator.set_credentials(auth_id, 'b@example.com', 'senha-nova1')
    assert (await authenticator.log_in('b@example.com', 'senha-nova1'))['auth_id'] == auth_id
    with pytest.raises(exceptions.InvalidCredentials):
        await authenticator.log_in('a@example.com', 'senha-antiga')


async def test_a_failed_save_deletes_the_identity_it_created(session, kratos, doctor):
    # The new user's auth_id clashes with the doctor's: the insert breaks.
    kratos.next_id = auth_id = str(doctor.auth_id)
    with pytest.raises(exceptions.BusinessError):
        await reception.User.create().create_doctor(session, 'Dra. Bia', 'bia@example.com', 'segredo123')
    assert ('DELETE', f'/admin/identities/{auth_id}') in kratos.calls

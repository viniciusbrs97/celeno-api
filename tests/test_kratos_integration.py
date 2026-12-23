"""The real Kratos of KRATOS_PUBLIC_URL/KRATOS_ADMIN_URL, through Authentication: skipped when it is not running."""
import uuid

import httpx
import pytest

from app import exceptions
from app.core import config
from app.infrastructure import auth

pytestmark = [pytest.mark.anyio, pytest.mark.real_kratos]


@pytest.fixture(autouse=True)
async def running():
    try:
        async with httpx.AsyncClient() as client:
            (await client.get(f'{config.KRATOS_PUBLIC_URL}/health/ready')).raise_for_status()
    except httpx.HTTPError:
        pytest.skip('Kratos is not running')


async def test_an_identity_lives_logs_in_changes_its_credentials_and_goes():
    authenticator = auth.Authentication.create_authenticator()
    email, other = f'check-{uuid.uuid4().hex}@example.com', f'check-{uuid.uuid4().hex}@example.com'
    auth_id = await authenticator.create_identity(email, 'senha-antiga-1')
    try:
        await authenticator.set_credentials(auth_id, email, 'senha-antiga-1')  # no session yet: nothing to end
        login = await authenticator.log_in(email, 'senha-antiga-1')
        assert (await authenticator.whoami(login['token']))['auth_id'] == auth_id
        await authenticator.set_credentials(auth_id, other, 'senha-nova-12')
        with pytest.raises(exceptions.NotAuthenticated):  # the sessions of the old password end
            await authenticator.whoami(login['token'])
        assert (await authenticator.log_in(other, 'senha-nova-12'))['auth_id'] == auth_id
        with pytest.raises(exceptions.InvalidCredentials):
            await authenticator.log_in(email, 'senha-antiga-1')
    finally:
        await authenticator.delete_identity(auth_id)
    with pytest.raises(exceptions.InvalidCredentials):
        await authenticator.log_in(other, 'senha-nova-12')

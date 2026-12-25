"""The admin: made by our command, registers the doctors and sees nothing clinical."""
import pytest

pytestmark = pytest.mark.anyio


async def test_the_admin_logs_in_and_sees_their_profile(log_in_as, admin):
    me = (await log_in_as(admin).get('/users/me')).json()
    assert me['role'] == 'admin' and me['name'] == 'Admin'


@pytest.mark.parametrize('path', ['/patients', '/medications', '/diseases', '/accesses'])
async def test_the_admin_sees_nothing_clinical(log_in_as, admin, path):
    answer = await log_in_as(admin).get(path)
    assert answer.status_code == 403 and answer.json()['errorCode'] == 'not-allowed'


async def test_the_admin_cannot_read_a_patient(log_in_as, admin, patient):
    assert (await log_in_as(admin).get(f'/patients/{patient}')).status_code == 403

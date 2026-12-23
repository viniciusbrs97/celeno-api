"""The pens: the doctor's catalog of brands and their doses, picked in each follow-up."""
import pytest

pytestmark = pytest.mark.anyio

OZEMPIC = {'brand': 'Ozempic', 'dosesMg': [1, 0.25, 0.5, 0.5]}


async def test_the_doctor_registers_a_pen_with_its_doses_in_order(client):
    created = await client.post('/pens', json=OZEMPIC)
    assert created.status_code == 201, created.text
    assert created.json()['brand'] == 'Ozempic' and created.json()['dosesMg'] == [0.25, 0.5, 1.0]


async def test_a_brand_is_not_registered_twice_ignoring_case(client):
    await client.post('/pens', json=OZEMPIC)
    answer = await client.post('/pens', json={**OZEMPIC, 'brand': 'OZEMPIC'})
    assert answer.status_code == 409
    assert answer.json()['errorCode'] == 'pen-brand-taken'


async def test_editing_and_deleting_a_pen(client):
    pen = (await client.post('/pens', json=OZEMPIC)).json()['id']
    edited = await client.put(f'/pens/{pen}', json={'brand': 'Mounjaro', 'dosesMg': [2.5, 5]})
    assert edited.status_code == 200
    assert edited.json()['brand'] == 'Mounjaro' and edited.json()['dosesMg'] == [2.5, 5.0]
    assert (await client.delete(f'/pens/{pen}')).status_code == 204
    assert (await client.get('/pens')).json() == []


@pytest.mark.parametrize('doses', [[], [0], [51]])
async def test_a_pen_needs_a_positive_dose(client, doses):
    assert (await client.post('/pens', json={'brand': 'Ozempic', 'dosesMg': doses})).status_code == 422


async def test_a_patient_cannot_see_the_pens(log_in_as, patient_user):
    answer = await log_in_as(patient_user).get('/pens')
    assert answer.status_code == 403

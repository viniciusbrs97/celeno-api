"""The medications: the doctor's list, in two categories. A pen (brand and doses in mg) is what a follow-up picks; a
general medication has its route, unit and concentrations."""
import pytest

pytestmark = pytest.mark.anyio

OZEMPIC = {'category': 'pen', 'name': 'Ozempic', 'concentrations': [1, 0.25, 0.5, 0.5]}
RYBELSUS = {'category': 'general', 'name': 'Rybelsus', 'route': 'oral_tablets', 'unit': 'mg',
            'concentrations': [14, 3, 7]}


async def test_the_doctor_registers_a_pen_with_its_doses_in_order(client):
    created = await client.post('/medications', json=OZEMPIC)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body['category'] == 'pen' and body['name'] == 'Ozempic'
    assert body['route'] == 'subcutaneous' and body['unit'] == 'mg'
    assert body['concentrations'] == [0.25, 0.5, 1.0]


async def test_a_pen_ignores_the_route_and_unit_sent(client):
    created = await client.post('/medications', json={**OZEMPIC, 'route': 'topical', 'unit': '%'})
    assert created.json()['route'] == 'subcutaneous' and created.json()['unit'] == 'mg'


async def test_a_general_medication_keeps_its_route_and_unit(client):
    created = await client.post('/medications', json=RYBELSUS)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body['route'] == 'oral_tablets' and body['unit'] == 'mg' and body['concentrations'] == [3, 7, 14]


async def test_a_general_medication_may_have_no_concentrations(client):
    created = await client.post('/medications', json={'category': 'general', 'name': 'Hipoglós', 'route': 'topical',
                                                       'unit': 'mg', 'concentrations': []})
    assert created.status_code == 201, created.text
    assert created.json()['concentrations'] == [] and created.json()['unit'] is None


@pytest.mark.parametrize('medication', [
    {**RYBELSUS, 'route': None},
    {**RYBELSUS, 'concentrations': [500], 'unit': None},
    {**OZEMPIC, 'concentrations': []},
    {**OZEMPIC, 'concentrations': [60]},
], ids=['general-without-route', 'concentrations-without-unit', 'pen-without-dose', 'pen-over-50-mg'])
async def test_what_a_medication_needs(client, medication):
    answer = await client.post('/medications', json=medication)
    assert answer.status_code == 422, answer.text
    assert answer.json()['errorCode'] == 'invalid-medication'


@pytest.mark.parametrize('concentrations', [[0], [-1], [100000]])
async def test_a_concentration_is_positive_and_bounded(client, concentrations):
    assert (await client.post('/medications', json={**RYBELSUS, 'concentrations': concentrations})).status_code == 422


async def test_the_same_name_and_route_is_refused_ignoring_case(client):
    await client.post('/medications', json=RYBELSUS)
    answer = await client.post('/medications', json={**RYBELSUS, 'name': 'RYBELSUS'})
    assert answer.status_code == 409
    assert answer.json()['errorCode'] == 'medication-taken'


async def test_the_same_name_with_another_route_is_accepted(client):
    await client.post('/medications', json=RYBELSUS)
    answer = await client.post('/medications', json={**RYBELSUS, 'route': 'oral_drops', 'unit': 'mg/mL'})
    assert answer.status_code == 201, answer.text


async def test_a_subcutaneous_general_with_a_pens_name_is_taken(client):
    await client.post('/medications', json=OZEMPIC)
    answer = await client.post('/medications', json={'category': 'general', 'name': 'ozempic',
                                                      'route': 'subcutaneous', 'unit': 'mg', 'concentrations': [1]})
    assert answer.status_code == 409


async def test_editing_and_deleting_a_medication(client):
    medication = (await client.post('/medications', json=OZEMPIC)).json()['id']
    edited = await client.put(f'/medications/{medication}', json={**RYBELSUS, 'name': 'Ozempic oral'})
    assert edited.status_code == 200, edited.text
    assert edited.json()['category'] == 'general' and edited.json()['route'] == 'oral_tablets'
    assert (await client.delete(f'/medications/{medication}')).status_code == 204
    assert (await client.get('/medications')).json() == []


async def test_an_unknown_medication_is_not_found(client):
    answer = await client.put('/medications/999', json=RYBELSUS)
    assert answer.status_code == 404
    assert answer.json()['errorCode'] == 'medication-not-found'


async def test_a_patient_cannot_see_the_medications(log_in_as, patient_user):
    assert (await log_in_as(patient_user).get('/medications')).status_code == 403


async def test_a_medication_in_use_cannot_be_deleted(client, patient):
    medication = (await client.post('/medications', json=RYBELSUS)).json()['id']
    record = {'name': 'Maria Souza', 'heightM': 1.65, 'medicationIds': [medication]}
    edited = await client.put(f'/patients/{patient}', json=record)
    assert edited.status_code == 200, edited.text
    answer = await client.delete(f'/medications/{medication}')
    assert answer.status_code == 409
    assert answer.json()['errorCode'] == 'in-use' and answer.json()['patients'] == 1
    assert (await client.delete(f'/patients/{patient}', params={'confirmed': 'true'})).status_code == 204
    assert (await client.delete(f'/medications/{medication}')).status_code == 204

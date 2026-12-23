"""The diseases: the doctor's list of CID and name, which the patient record picks from."""
import pytest

pytestmark = pytest.mark.anyio

OBESITY = {'cid': 'E66', 'name': 'Obesidade'}


async def test_the_doctor_registers_a_disease(client):
    created = await client.post('/diseases', json=OBESITY)
    assert created.status_code == 201, created.text
    assert created.json()['cid'] == 'E66' and created.json()['name'] == 'Obesidade'


async def test_a_cid_is_stored_trimmed_and_in_capitals(client):
    created = await client.post('/diseases', json={'cid': ' e66.0 ', 'name': ' Obesidade grau I '})
    assert created.status_code == 201, created.text
    assert created.json()['cid'] == 'E66.0' and created.json()['name'] == 'Obesidade grau I'


@pytest.mark.parametrize('cid', ['E6', '66E', 'E66.123', 'EE66', 'E66.'])
async def test_a_cid_follows_the_icd10(client, cid):
    answer = await client.post('/diseases', json={**OBESITY, 'cid': cid})
    assert answer.status_code == 422, answer.text
    assert answer.json()['errorCode'] == 'invalid-cid'


async def test_a_cid_is_not_registered_twice(client):
    await client.post('/diseases', json=OBESITY)
    answer = await client.post('/diseases', json={'cid': 'e66', 'name': 'Sobrepeso'})
    assert answer.status_code == 409
    assert answer.json()['errorCode'] == 'cid-taken'


async def test_a_name_is_not_registered_twice_ignoring_case(client):
    await client.post('/diseases', json=OBESITY)
    answer = await client.post('/diseases', json={'cid': 'E66.9', 'name': 'OBESIDADE'})
    assert answer.status_code == 409
    assert answer.json()['errorCode'] == 'disease-name-taken'


async def test_the_list_is_in_cid_order(client):
    await client.post('/diseases', json={'cid': 'I10', 'name': 'Hipertensão arterial essencial'})
    await client.post('/diseases', json=OBESITY)
    assert [disease['cid'] for disease in (await client.get('/diseases')).json()] == ['E66', 'I10']


async def test_editing_and_deleting_a_disease(client):
    disease = (await client.post('/diseases', json=OBESITY)).json()['id']
    edited = await client.put(f'/diseases/{disease}', json={'cid': 'E66.0', 'name': 'Obesidade'})
    assert edited.status_code == 200, edited.text
    assert edited.json()['cid'] == 'E66.0'
    assert (await client.delete(f'/diseases/{disease}')).status_code == 204
    assert (await client.get('/diseases')).json() == []


async def test_an_unknown_disease_is_not_found(client):
    answer = await client.delete('/diseases/999')
    assert answer.status_code == 404
    assert answer.json()['errorCode'] == 'disease-not-found'


async def test_a_patient_cannot_see_the_diseases(log_in_as, patient_user):
    assert (await log_in_as(patient_user).get('/diseases')).status_code == 403


async def test_a_disease_in_use_cannot_be_deleted(client, patient):
    disease = (await client.post('/diseases', json=OBESITY)).json()['id']
    record = {'name': 'Maria Souza', 'heightM': 1.65, 'diseaseIds': [disease]}
    edited = await client.put(f'/patients/{patient}', json=record)
    assert edited.status_code == 200, edited.text
    answer = await client.delete(f'/diseases/{disease}')
    assert answer.status_code == 409
    assert answer.json()['errorCode'] == 'in-use' and answer.json()['patients'] == 1
    assert (await client.delete(f'/patients/{patient}', params={'confirmed': 'true'})).status_code == 204
    assert (await client.delete(f'/diseases/{disease}')).status_code == 204

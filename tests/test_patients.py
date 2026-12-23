"""The patients: the doctor registers hers, the patient reads only their own record, nobody else."""
from decimal import Decimal

import pytest
from sqlalchemy import text

from app import models

pytestmark = pytest.mark.anyio

MARIA = {'name': 'Maria Souza', 'email': 'Maria@Example.com', 'heightM': 1.65,
         'diseaseIds': [], 'medicationIds': [], 'nutritionist': True}


async def test_the_doctor_registers_and_reads_a_patient(client, doctor):
    created = await client.post('/patients', json=MARIA)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body['doctorId'] == str(doctor.id) and body['doctorName'] == 'Dra. Check'
    assert body['userId'] is None and body['heightM'] == 1.65 and body['email'] == 'maria@example.com'
    assert body['diseases'] == [] and body['medications'] == [] and body['nutritionist'] is True
    assert 'inviteTokenHash' not in body
    assert (await client.get(f'/patients/{body["id"]}')).json() == body


async def test_the_list_has_only_her_patients(client, session, patient, other_doctor):
    session.add(models.Patient(doctor_id=other_doctor.id, name='Ana Lima', height_m=Decimal('1.60')))
    await session.commit()
    listed = (await client.get('/patients')).json()
    assert [found['id'] for found in listed] == [patient]


async def test_another_doctor_cannot_read_or_edit_the_patient(log_in_as, patient, other_doctor):
    client = log_in_as(other_doctor)
    for answer in (await client.get(f'/patients/{patient}'), await client.put(f'/patients/{patient}', json=MARIA)):
        assert answer.status_code == 403
        assert answer.json()['errorCode'] == 'not-allowed'


async def test_the_patient_reads_only_their_own_record(log_in_as, session, doctor, patient, patient_user):
    other = models.Patient(doctor_id=doctor.id, name='Ana Lima', height_m=Decimal('1.60'))
    session.add(other)
    await session.commit()
    client = log_in_as(patient_user)
    assert (await client.get(f'/patients/{patient}')).status_code == 200
    assert (await client.get(f'/patients/{other.id}')).status_code == 403
    assert (await client.put(f'/patients/{patient}', json=MARIA)).status_code == 403
    assert (await client.get('/patients')).status_code == 403


async def test_me_of_a_patient_tells_their_patient_id(log_in_as, patient, patient_user):
    me = (await log_in_as(patient_user).get('/users/me')).json()
    assert me['role'] == 'patient' and me['patientId'] == patient


@pytest.mark.parametrize('height', [0.49, 2.51])
async def test_height_out_of_range_is_a_422(client, height):
    assert (await client.post('/patients', json={**MARIA, 'heightM': height})).status_code == 422


async def test_deleting_needs_confirmation(client, session, patient):
    refused = await client.delete(f'/patients/{patient}')
    assert refused.status_code == 409
    assert refused.json()['errorCode'] == 'deletion-needs-confirmation'
    assert (await client.delete(f'/patients/{patient}', params={'confirmed': 'true'})).status_code == 204
    gone = await client.get(f'/patients/{patient}')
    assert gone.status_code == 404 and gone.json()['errorCode'] == 'patient-not-found'
    assert await session.scalar(text('select count(*) from patients')) == 0


async def test_another_doctor_cannot_invite_or_delete_the_patient(log_in_as, patient, other_doctor):
    client = log_in_as(other_doctor)
    assert (await client.post(f'/patients/{patient}/invite')).status_code == 403
    assert (await client.delete(f'/patients/{patient}', params={'confirmed': 'true'})).status_code == 403


async def test_the_patient_cannot_invite_or_delete_themself(log_in_as, patient, patient_user):
    client = log_in_as(patient_user)
    assert (await client.post(f'/patients/{patient}/invite')).status_code == 403
    assert (await client.delete(f'/patients/{patient}', params={'confirmed': 'true'})).status_code == 403


async def test_renaming_the_patient_renames_their_access(log_in_as, session, doctor, patient, patient_user):
    """A correction of the name reaches every copy of it: the access log shows the user's name."""
    edited = await log_in_as(doctor).put(f'/patients/{patient}', json={**MARIA, 'name': 'Maria Sousa'})
    assert edited.status_code == 200, edited.text
    name = await session.scalar(text('select name from users where id = :id'), {'id': patient_user.id})
    assert name == 'Maria Sousa'


async def register(client, path, body) -> int:
    created = await client.post(path, json=body)
    assert created.status_code == 201, created.text
    return created.json()['id']


async def test_the_record_lists_its_diseases_and_medications(client):
    i10 = await register(client, '/diseases', {'cid': 'I10', 'name': 'Hipertensão arterial essencial'})
    e66 = await register(client, '/diseases', {'cid': 'E66', 'name': 'Obesidade'})
    rybelsus = await register(client, '/medications', {'category': 'general', 'name': 'Rybelsus',
                                                       'route': 'oral_tablets', 'unit': 'mg', 'concentrations': [3]})
    ozempic = await register(client, '/medications', {'category': 'pen', 'name': 'Ozempic', 'concentrations': [1]})
    created = await client.post('/patients', json={**MARIA, 'diseaseIds': [i10, e66, e66],
                                                   'medicationIds': [rybelsus, ozempic]})
    assert created.status_code == 201, created.text
    body = created.json()
    assert [disease['cid'] for disease in body['diseases']] == ['E66', 'I10']
    assert body['diseases'][0] == {'id': e66, 'cid': 'E66', 'name': 'Obesidade'}
    assert [{key: value for key, value in medication.items() if key != 'id'} for medication in body['medications']] == [
        {'name': 'Ozempic', 'category': 'pen', 'route': 'subcutaneous'},
        {'name': 'Rybelsus', 'category': 'general', 'route': 'oral_tablets'}]
    assert (await client.get(f'/patients/{body["id"]}')).json() == body
    assert (await client.get('/patients')).json()[0]['diseases'] == body['diseases']


async def test_an_unknown_disease_or_medication_is_refused(client):
    answer = await client.post('/patients', json={**MARIA, 'diseaseIds': [999]})
    assert answer.status_code == 422
    assert answer.json()['errorCode'] == 'unknown-disease'
    answer = await client.post('/patients', json={**MARIA, 'medicationIds': [999]})
    assert answer.status_code == 422
    assert answer.json()['errorCode'] == 'unknown-medication'
    assert (await client.get('/patients')).json() == []


async def test_editing_replaces_the_lists(client, patient):
    i10 = await register(client, '/diseases', {'cid': 'I10', 'name': 'Hipertensão arterial essencial'})
    edited = await client.put(f'/patients/{patient}', json={**MARIA, 'diseaseIds': [i10, i10]})
    assert edited.status_code == 200, edited.text
    assert [disease['id'] for disease in edited.json()['diseases']] == [i10]
    edited = await client.put(f'/patients/{patient}', json={**MARIA, 'diseaseIds': []})
    assert edited.json()['diseases'] == []
    assert (await client.get(f'/patients/{patient}')).json()['diseases'] == []


async def test_a_renamed_disease_shows_in_the_record(client, patient):
    e66 = await register(client, '/diseases', {'cid': 'E66', 'name': 'Obesidade'})
    await client.put(f'/patients/{patient}', json={**MARIA, 'diseaseIds': [e66]})
    await client.put(f'/diseases/{e66}', json={'cid': 'E66', 'name': 'Obesidade grau I'})
    assert (await client.get(f'/patients/{patient}')).json()['diseases'][0]['name'] == 'Obesidade grau I'


async def test_the_patient_sees_their_lists(client, log_in_as, patient, patient_user):
    e66 = await register(client, '/diseases', {'cid': 'E66', 'name': 'Obesidade'})
    await client.put(f'/patients/{patient}', json={**MARIA, 'diseaseIds': [e66]})
    answer = await log_in_as(patient_user).get(f'/patients/{patient}')
    assert answer.status_code == 200, answer.text
    assert answer.json()['diseases'] == [{'id': e66, 'cid': 'E66', 'name': 'Obesidade'}]

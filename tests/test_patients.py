"""The patients: the doctor registers hers, the patient reads only their own record, nobody else."""
from decimal import Decimal

import pytest
from sqlalchemy import text

from app import models

pytestmark = pytest.mark.anyio

MARIA = {'name': 'Maria Souza', 'email': 'Maria@Example.com', 'heightM': 1.65,
         'conditions': 'Hipertensão\nDiabetes tipo 2', 'medications': 'Losartana 50 mg', 'nutritionist': True}


async def test_the_doctor_registers_and_reads_a_patient(client, doctor):
    created = await client.post('/patients', json=MARIA)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body['doctorId'] == str(doctor.id) and body['doctorName'] == 'Dra. Check'
    assert body['userId'] is None and body['heightM'] == 1.65 and body['email'] == 'maria@example.com'
    assert body['conditions'] == MARIA['conditions'] and body['nutritionist'] is True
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

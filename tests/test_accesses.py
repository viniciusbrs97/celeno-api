"""The accesses: every login and every read of a patient's record, for the doctor to see."""
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import text

from app import models
from tests import conftest

pytestmark = pytest.mark.anyio


async def test_a_login_is_recorded(anonymous_client, doctor):
    await anonymous_client.post('/auth/login', json={'email': 'doctor@example.com',
                                                     'password': conftest.DOCTOR_PASSWORD})
    listed = await anonymous_client.get('/accesses')
    assert listed.status_code == 200, listed.text
    first = listed.json()[0]
    assert {key: first[key] for key in ('userName', 'action', 'patientName')} == \
        {'userName': 'Dra. Check', 'action': 'login', 'patientName': None}
    assert first['at']


async def test_reading_a_patient_is_recorded_with_who_and_whom(log_in_as, doctor, patient, patient_user):
    assert (await log_in_as(patient_user).get(f'/patients/{patient}')).status_code == 200
    listed = (await log_in_as(doctor).get('/accesses')).json()
    assert [(found['userName'], found['action'], found['patientName']) for found in listed] == \
        [('Maria Souza', 'patient-read', 'Maria Souza')]


async def test_newest_first_and_at_most_200(client, session, doctor):
    start = datetime(2026, 1, 1, tzinfo=UTC)
    session.add_all([models.Access(user_id=doctor.id, action='login', at=start + timedelta(minutes=minute))
                     for minute in range(201)])
    await session.commit()
    listed = (await client.get('/accesses')).json()
    assert len(listed) == 200
    assert datetime.fromisoformat(listed[0]['at']) == start + timedelta(minutes=200)


async def test_only_the_doctor_sees_the_accesses(log_in_as, patient_user):
    assert (await log_in_as(patient_user).get('/accesses')).status_code == 403


async def test_deleting_the_patient_deletes_their_accesses(log_in_as, session, doctor, patient, patient_user):
    api = log_in_as(patient_user)
    api.cookies.clear()
    await api.post('/auth/login', json={'email': 'maria@example.com', 'password': 'segredo123'})
    await api.get(f'/patients/{patient}')
    api = log_in_as(doctor)
    await api.get(f'/patients/{patient}')
    assert (await api.delete(f'/patients/{patient}', params={'confirmed': 'true'})).status_code == 204
    left = await session.scalar(text('select count(*) from accesses where patient_id = :patient or user_id = :user'),
                                {'patient': patient, 'user': patient_user.id})
    assert left == 0


async def test_a_doctor_sees_only_what_concerns_them(log_in_as, session, doctor, other_doctor, patient,
                                                     patient_user):
    session.add(models.Patient(doctor_id=other_doctor.id, name='João Lima', height_m=Decimal('1.80')))
    await session.commit()
    session.add_all([models.Access(user_id=other_doctor.id, action='login'),
                     models.Access(user_id=doctor.id, action='login'),
                     models.Access(user_id=patient_user.id, action='login'),
                     models.Access(user_id=patient_user.id, action='patient-read', patient_id=patient)])
    await session.commit()
    mine = (await log_in_as(doctor).get('/accesses')).json()
    assert sorted((found['userName'], found['action']) for found in mine) == \
        [('Dra. Check', 'login'), ('Maria Souza', 'login'), ('Maria Souza', 'patient-read')]
    theirs = (await log_in_as(other_doctor).get('/accesses')).json()
    assert [(found['userName'], found['action']) for found in theirs] == [('Dra. Outra', 'login')]

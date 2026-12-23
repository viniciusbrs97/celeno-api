"""The follow-ups: weight and pen per visit, the BMI from the patient's height."""
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import text

from app import models

pytestmark = pytest.mark.anyio

VISIT = {'date': '2026-10-01', 'weightKg': 98}


async def add(client, patient, **changes):
    return await client.post(f'/patients/{patient}/follow-ups', json={**VISIT, **changes})


async def test_a_follow_up_comes_back_with_the_bmi(client, patient):
    created = await add(client, patient)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body['bmi'] == 36.0 and body['weightKg'] == 98.0 and body['patientId'] == patient
    assert body['penBrand'] is None and body['penDoseMg'] is None


async def test_the_pen_and_dose_are_copied_from_the_catalog(client, patient, pen):
    created = (await add(client, patient, penId=pen, doseMg=0.5)).json()
    assert created['penBrand'] == 'Ozempic' and created['penDoseMg'] == 0.5
    assert (await client.delete(f'/medications/{pen}')).status_code == 204
    kept = (await client.get(f'/patients/{patient}/follow-ups')).json()[0]
    assert kept['penBrand'] == 'Ozempic' and kept['penDoseMg'] == 0.5


async def test_a_dose_the_pen_does_not_have_is_refused(client, patient, pen):
    answer = await add(client, patient, penId=pen, doseMg=2)
    assert answer.status_code == 422
    assert answer.json()['errorCode'] == 'pen-dose-not-found'


async def test_a_follow_up_takes_only_a_pen(client, patient):
    rybelsus = (await client.post('/medications', json={'category': 'general', 'name': 'Rybelsus',
                                                         'route': 'oral_tablets', 'unit': 'mg',
                                                         'concentrations': [3]})).json()['id']
    answer = await add(client, patient, penId=rybelsus, doseMg=3)
    assert answer.status_code == 422
    assert answer.json()['errorCode'] == 'not-a-pen'


async def test_pen_and_dose_come_together(client, patient, pen):
    assert (await add(client, patient, penId=pen)).status_code == 422
    assert (await add(client, patient, doseMg=0.5)).status_code == 422


async def test_one_follow_up_per_day(client, patient):
    await add(client, patient)
    answer = await add(client, patient, weightKg=97)
    assert answer.status_code == 409
    assert answer.json()['errorCode'] == 'follow-up-date-taken'


async def test_a_future_date_is_refused_and_a_past_one_is_not(client, patient):
    tomorrow = datetime.now(ZoneInfo('America/Sao_Paulo')).date() + timedelta(days=1)
    answer = await add(client, patient, date=tomorrow.isoformat())
    assert answer.status_code == 422
    assert answer.json()['errorCode'] == 'follow-up-date-in-future'
    assert (await add(client, patient, date='2025-01-10')).status_code == 201


async def test_follow_ups_come_in_date_order(client, patient):
    await add(client, patient, date='2026-11-01', weightKg=96.2)
    await add(client, patient, date='2026-10-01')
    listed = (await client.get(f'/patients/{patient}/follow-ups')).json()
    assert [found['date'] for found in listed] == ['2026-10-01', '2026-11-01']


async def test_editing_the_height_recalculates_the_bmi(client, patient):
    await add(client, patient)
    edited = await client.put(f'/patients/{patient}', json={'name': 'Maria Souza', 'heightM': 1.70})
    assert edited.status_code == 200
    assert (await client.get(f'/patients/{patient}/follow-ups')).json()[0]['bmi'] == 33.9


async def test_the_patient_reads_but_does_not_write_follow_ups(client, log_in_as, patient, patient_user):
    follow_up = (await add(client, patient)).json()['id']
    patient_client = log_in_as(patient_user)
    assert (await patient_client.get(f'/patients/{patient}/follow-ups')).status_code == 200
    assert (await add(patient_client, patient, date='2026-11-01')).status_code == 403
    assert (await patient_client.put(f'/follow-ups/{follow_up}', json=VISIT)).status_code == 403
    assert (await patient_client.delete(f'/follow-ups/{follow_up}')).status_code == 403


async def test_editing_and_deleting_a_follow_up(client, patient, pen):
    follow_up = (await add(client, patient, penId=pen, doseMg=0.5)).json()['id']
    edited = await client.put(f'/follow-ups/{follow_up}', json={**VISIT, 'weightKg': 97.5, 'penId': None})
    assert edited.status_code == 200, edited.text
    assert edited.json()['weightKg'] == 97.5 and edited.json()['penBrand'] is None
    assert edited.json()['penDoseMg'] is None
    assert (await client.delete(f'/follow-ups/{follow_up}')).status_code == 204
    assert (await client.get(f'/patients/{patient}/follow-ups')).json() == []


async def test_deleting_the_patient_takes_the_follow_ups(client, session, patient):
    await add(client, patient)
    assert (await client.delete(f'/patients/{patient}', params={'confirmed': 'true'})).status_code == 204
    assert await session.scalar(text('select count(*) from follow_ups')) == 0


async def test_an_edit_without_the_pen_keeps_the_one_saved(client, patient, pen):
    """The pen lost that dose, or left the catalog: fixing the weight keeps what the visit had."""
    follow_up = (await add(client, patient, penId=pen, doseMg=0.5)).json()['id']
    assert (await client.put(f'/medications/{pen}', json={'category': 'pen', 'name': 'Ozempic', 'concentrations': [1]})).status_code == 200
    edited = await client.put(f'/follow-ups/{follow_up}', json={**VISIT, 'weightKg': 97.5})
    assert edited.status_code == 200, edited.text
    assert edited.json()['penBrand'] == 'Ozempic' and edited.json()['penDoseMg'] == 0.5
    assert (await client.delete(f'/medications/{pen}')).status_code == 204
    edited = await client.put(f'/follow-ups/{follow_up}', json={**VISIT, 'weightKg': 97})
    assert edited.json()['weightKg'] == 97 and edited.json()['penBrand'] == 'Ozempic'
    assert edited.json()['penDoseMg'] == 0.5


async def test_a_patient_cannot_read_the_follow_ups_of_another(client, log_in_as, session, doctor, patient,
                                                                patient_user):
    other = models.Patient(doctor_id=doctor.id, name='Ana Lima', height_m=Decimal('1.60'))
    session.add(other)
    await session.commit()
    await add(client, other.id)
    answer = await log_in_as(patient_user).get(f'/patients/{other.id}/follow-ups')
    assert answer.status_code == 403
    assert answer.json()['errorCode'] == 'not-allowed'


async def test_another_doctor_cannot_touch_the_follow_ups(client, log_in_as, patient, other_doctor):
    follow_up = (await add(client, patient)).json()['id']
    other = log_in_as(other_doctor)
    assert (await other.get(f'/patients/{patient}/follow-ups')).status_code == 403
    assert (await add(other, patient, date='2026-11-01')).status_code == 403
    assert (await other.put(f'/follow-ups/{follow_up}', json=VISIT)).status_code == 403
    assert (await other.delete(f'/follow-ups/{follow_up}')).status_code == 403

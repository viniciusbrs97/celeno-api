"""The feedback: doctors and patients rate the system, and the admin reads it all."""
from datetime import UTC, datetime, timedelta

import pytest

from app import models
from app.core import database

pytestmark = pytest.mark.anyio


async def test_a_patient_sends_feedback_and_the_admin_reads_it(log_in_as, patient_user, admin):
    sent = await log_in_as(patient_user).post('/feedbacks', json={'rating': 5, 'comment': '  Muito fácil de usar  '})
    assert sent.status_code == 201, sent.text
    assert {key: sent.json()[key] for key in ('rating', 'comment')} == {'rating': 5, 'comment': 'Muito fácil de usar'}
    listed = (await log_in_as(admin).get('/feedbacks')).json()
    assert [{key: found[key] for key in ('name', 'role', 'rating', 'comment')} for found in listed] == \
        [{'name': 'Maria Souza', 'role': 'patient', 'rating': 5, 'comment': 'Muito fácil de usar'}]
    assert listed[0]['createdAt']


async def test_a_doctor_sends_only_a_rating(client, log_in_as, admin):
    assert (await client.post('/feedbacks', json={'rating': 4})).status_code == 201
    listed = (await log_in_as(admin).get('/feedbacks')).json()
    assert [(found['name'], found['role'], found['rating'], found['comment']) for found in listed] == \
        [('Dra. Check', 'doctor', 4, None)]


async def test_a_blank_comment_is_saved_as_none(client):
    assert (await client.post('/feedbacks', json={'rating': 3, 'comment': '   '})).json()['comment'] is None


@pytest.mark.parametrize('rating', [0, 6, 4.5, '5', None])
async def test_a_rating_out_of_1_to_5_is_refused(client, log_in_as, admin, rating):
    assert (await client.post('/feedbacks', json={'rating': rating})).status_code == 422
    assert (await log_in_as(admin).get('/feedbacks')).json() == []


async def test_a_missing_rating_is_refused(client):
    assert (await client.post('/feedbacks', json={'comment': 'oi'})).status_code == 422


async def test_the_comment_has_at_most_1000_characters(client):
    assert (await client.post('/feedbacks', json={'rating': 5, 'comment': 'a' * 1001})).status_code == 422
    assert (await client.post('/feedbacks', json={'rating': 5, 'comment': 'a' * 1000})).status_code == 201


async def test_the_admin_does_not_send_feedback(log_in_as, admin):
    answer = await log_in_as(admin).post('/feedbacks', json={'rating': 5})
    assert answer.status_code == 403 and answer.json()['errorCode'] == 'not-allowed'


async def test_only_the_admin_reads_feedbacks(log_in_as, doctor, patient_user):
    for user in (doctor, patient_user):
        answer = await log_in_as(user).get('/feedbacks')
        assert answer.status_code == 403 and answer.json()['errorCode'] == 'not-allowed'


async def test_someone_logged_out_cannot_send(anonymous_client):
    assert (await anonymous_client.post('/feedbacks', json={'rating': 5})).status_code == 401


async def test_newest_first_and_at_most_200(log_in_as, session, doctor, admin):
    start = datetime(2026, 1, 1, tzinfo=UTC)
    session.add_all([models.Feedback(user_id=doctor.id, rating=5, created_at=start + timedelta(minutes=minute))
                     for minute in range(201)])
    await session.commit()
    listed = (await log_in_as(admin).get('/feedbacks')).json()
    assert len(listed) == 200
    assert datetime.fromisoformat(listed[0]['createdAt']) == start + timedelta(minutes=200)


async def test_deleting_the_patient_deletes_their_feedback(log_in_as, doctor, patient, patient_user, admin):
    assert (await log_in_as(patient_user).post('/feedbacks', json={'rating': 2})).status_code == 201
    assert (await log_in_as(doctor).delete(f'/patients/{patient}', params={'confirmed': 'true'})).status_code == 204
    assert (await log_in_as(admin).get('/feedbacks')).json() == []


async def test_a_comment_with_a_nul_character_is_refused(client, log_in_as, admin):
    assert (await client.post('/feedbacks', json={'rating': 5, 'comment': 'x\u0000'})).status_code == 422
    assert (await log_in_as(admin).get('/feedbacks')).json() == []


def test_a_failed_save_does_not_log_what_was_sent():
    """A database error prints its statement, never the values: a comment or a weight would reach the log."""
    assert database.engine.sync_engine.hide_parameters is True

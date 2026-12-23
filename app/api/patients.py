from fastapi import APIRouter, status

from app.api import camel, dependencies
from app.core import database
from app.schemas import follow_up, patient

router = APIRouter(prefix='/patients', tags=['patients'])


@router.get('')
async def list_patients(me: dependencies.MeDep, session: database.SessionDep):
    """The doctor's patients, by name. `403 not-allowed` for a patient."""
    return camel.to_camel(await me.list_patients(session))


@router.post('', status_code=status.HTTP_201_CREATED)
async def register_patient(body: patient.PatientInput, me: dependencies.MeDep, session: database.SessionDep):
    return camel.to_camel(await me.register_patient(session, body.model_dump()))


@router.get('/{patient_id}')
async def get_patient(patient_id: int, me: dependencies.MeDep, session: database.SessionDep):
    """Their doctor, or the patient themselves."""
    return camel.to_camel(await me.get_patient(session, patient_id))


@router.put('/{patient_id}')
async def edit_patient(patient_id: int, body: patient.PatientInput, me: dependencies.MeDep,
                       session: database.SessionDep):
    """Replaces the patient with the same payload as POST."""
    return camel.to_camel(await me.edit_patient(session, patient_id, body.model_dump()))


@router.delete('/{patient_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_patient(patient_id: int, me: dependencies.MeDep, session: database.SessionDep,
                         confirmed: bool = False):
    """Deletes the patient and everything of theirs. Without `confirmed`, `409 deletion-needs-confirmation`."""
    await me.delete_patient(session, patient_id, confirmed)


@router.get('/{patient_id}/follow-ups')
async def list_follow_ups(patient_id: int, me: dependencies.MeDep, session: database.SessionDep):
    """In date order, each with its `bmi`. Their doctor, or the patient themselves."""
    return camel.to_camel(await me.list_follow_ups(session, patient_id))


@router.post('/{patient_id}/follow-ups', status_code=status.HTTP_201_CREATED)
async def register_follow_up(patient_id: int, body: follow_up.FollowUpInput, me: dependencies.MeDep,
                             session: database.SessionDep):
    """`penId` and `doseMg` from the catalog: the follow-up keeps a copy of the brand and the dose
    (`422 pen-dose-not-found`). One per day (`409 follow-up-date-taken`), never in the future."""
    return camel.to_camel(await me.register_follow_up(session, patient_id, body.model_dump()))


@router.post('/{patient_id}/invite')
async def invite_patient(patient_id: int, me: dependencies.MeDep, session: database.SessionDep):
    """`{link, expiresAt}`: a one-time link for the doctor to send, valid for 7 days; a new one replaces it.
    `422 patient-email-missing`, `409 email-already-registered` when the email is someone else's."""
    return camel.to_camel(await me.invite_patient(session, patient_id))

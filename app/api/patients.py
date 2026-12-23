from fastapi import APIRouter, status

from app.api import camel, dependencies
from app.core import database
from app.schemas import patient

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

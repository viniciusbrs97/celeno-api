from fastapi import APIRouter, status

from app.api import camel, dependencies
from app.core import database
from app.schemas import medication

router = APIRouter(prefix='/medications', tags=['medications'])

# The doctor's list: `403 not-allowed` for a patient.


@router.get('')
async def list_medications(me: dependencies.MeDep, session: database.SessionDep):
    """The pens first, then by name."""
    return camel.to_camel(await me.list_medications(session))


@router.post('', status_code=status.HTTP_201_CREATED)
async def register_medication(body: medication.MedicationInput, me: dependencies.MeDep,
                              session: database.SessionDep):
    """The concentrations come back in order, without repeats. `409 medication-taken`: the same name (ignoring case)
    and route. `422 invalid-medication`: a pen without a dose or over 50 mg, a general one without its route, or
    concentrations without their unit."""
    return camel.to_camel(await me.register_medication(session, body.model_dump()))


@router.put('/{medication_id}')
async def edit_medication(medication_id: int, body: medication.MedicationInput, me: dependencies.MeDep,
                          session: database.SessionDep):
    return camel.to_camel(await me.edit_medication(session, medication_id, body.model_dump()))


@router.delete('/{medication_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_medication(medication_id: int, me: dependencies.MeDep, session: database.SessionDep):
    """The follow-ups keep their copy of a pen's name and dose."""
    await me.delete_medication(session, medication_id)

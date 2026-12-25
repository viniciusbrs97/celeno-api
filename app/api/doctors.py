import uuid

from fastapi import APIRouter, status

from app.api import camel, dependencies
from app.core import database
from app.schemas import doctor

router = APIRouter(prefix='/doctors', tags=['doctors'])

# Only the admin (`403 not-allowed`). An id that is not a doctor's, an admin's or a patient's included, is
# `404 doctor-not-found`.


@router.get('')
async def list_doctors(me: dependencies.MeDep, session: database.SessionDep):
    """By name, each with `status` ('pending', 'expired' or 'active') and, with no access yet, `inviteExpiresAt`."""
    return camel.to_camel(await me.list_doctors(session))


@router.post('', status_code=status.HTTP_201_CREATED)
async def register_doctor(body: doctor.DoctorInput, me: dependencies.MeDep, session: database.SessionDep):
    """`{doctor, link, expiresAt}`: the link is shown only now. `409 email-already-registered`."""
    return camel.to_camel(await me.register_doctor(session, body.model_dump()))


@router.post('/{doctor_id}/invite')
async def invite_doctor(doctor_id: uuid.UUID, me: dependencies.MeDep, session: database.SessionDep):
    """`{link, expiresAt}`, replacing the link before. With an access already, the link changes the password."""
    return camel.to_camel(await me.invite_doctor(session, doctor_id))


@router.delete('/{doctor_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_doctor(doctor_id: uuid.UUID, me: dependencies.MeDep, session: database.SessionDep) -> None:
    """`409 doctor-has-patients`, with `patients`, while any patient is theirs."""
    await me.delete_doctor(session, doctor_id)

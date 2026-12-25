from fastapi import APIRouter, Response

from app.api import auth, camel, dependencies
from app.core import database
from app.schemas import doctor

router = APIRouter(prefix='/doctor-invites', tags=['doctor-invites'])

# Public: the token in the link is the only credential. Unknown, used or expired, it is `404 invite-not-found`.


@router.get('/{token}')
async def get_doctor_invite(token: str, visitor: dependencies.VisitorDep, session: database.SessionDep):
    """Only the doctor's title and first name (`shortName`), for the greeting."""
    return camel.to_camel(await visitor.get_doctor_invite(session, token))


@router.post('/{token}')
async def accept_doctor_invite(token: str, body: doctor.AcceptDoctorInviteInput, response: Response,
                               visitor: dependencies.VisitorDep, session: database.SessionDep):
    """The password: the first time creates the access, a new link changes the password. The doctor comes back logged
    in, with the session cookie."""
    login = await visitor.accept_doctor_invite(session, token, body.password)
    auth.set_session_cookie(response, login)
    return camel.to_camel(login['user'])

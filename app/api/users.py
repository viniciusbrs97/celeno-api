from fastapi import APIRouter, Response

from app.api import auth, camel, dependencies
from app.core import database
from app.schemas import user

router = APIRouter(prefix='/users', tags=['users'])


@router.get('/me')
async def get_me(me: dependencies.MeDep, session: database.SessionDep):
    """With the `role`; a patient also gets the `patientId` of their record and their `doctorName`."""
    return camel.to_camel(await me.get_profile(session))


@router.put('/me')
async def edit_me(body: user.ProfileInput, response: Response, me: dependencies.MeDep, session: database.SessionDep):
    """One's own data, with `currentPassword` (`403 wrong-current-password`). A new email or `newPassword` changes the
    login, ends every session and comes back with a new session cookie. A patient's name is their doctor's to change
    (`403 not-allowed`). The same body as GET /users/me."""
    edited = await me.edit_profile(session, body.model_dump())
    if edited['token']:
        auth.set_session_cookie(response, edited)
    return camel.to_camel(edited['user'])

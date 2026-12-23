from fastapi import APIRouter, Response

from app.api import auth, camel, dependencies
from app.core import database
from app.schemas import invite

router = APIRouter(prefix='/invites', tags=['invites'])

# Public: the token in the link is the only credential. Unknown, used or expired, it is `404 invite-not-found`.


@router.get('/{token}')
async def get_invite(token: str, visitor: dependencies.VisitorDep, session: database.SessionDep):
    """Only the patient's first name, for the greeting."""
    return camel.to_camel(await visitor.get_invite(session, token))


@router.post('/{token}/accept')
async def accept_invite(token: str, body: invite.AcceptInviteInput, response: Response,
                        visitor: dependencies.VisitorDep, session: database.SessionDep):
    """The consent and the password: the first time creates the access, a new link changes the password and the
    email. The patient comes back logged in, with the session cookie."""
    login = await visitor.accept_invite(session, token, body.password)
    auth.set_session_cookie(response, login)
    return camel.to_camel(login['user'])

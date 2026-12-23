from fastapi import APIRouter, Response

from app.api import camel, dependencies
from app.core import config, database
from app.schemas import user

router = APIRouter(prefix='/auth', tags=['auth'])

# The front never talks to the identity provider: these routes run its flows and keep its session token in our cookie.


@router.post('/login')
async def log_in(body: user.LogInInput, response: Response, visitor: dependencies.VisitorDep,
                 session: database.SessionDep):
    """The user, and the session token goes in our cookie. `401 invalid-credentials`."""
    login = await visitor.log_in(session, body.email, body.password)
    set_session_cookie(response, login)
    return camel.to_camel(login['user'])


@router.post('/logout', status_code=204)
async def log_out(response: Response, visitor: dependencies.VisitorDep, session: database.SessionDep):
    """Revokes the session and drops the cookie. No session is not an error: leaving always works."""
    await visitor.log_out(session)
    response.delete_cookie(config.SESSION_COOKIE, path='/', secure=config.SESSION_COOKIE_SECURE, httponly=True,
                           samesite='strict')


def set_session_cookie(response: Response, login: dict) -> None:
    """The session token of a login ({'token', 'expires_at'}) in our cookie. Lives as long as the provider's session;
    HttpOnly keeps it away from JavaScript, Strict away from other sites."""
    response.set_cookie(config.SESSION_COOKIE, login['token'], expires=login['expires_at'], path='/',
                        secure=config.SESSION_COOKIE_SECURE, httponly=True, samesite='strict')

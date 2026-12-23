import secrets
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app import exceptions
from app.core import config, database
from app.domain import reception

BearerDep = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


async def get_me(request: Request, session: database.SessionDep) -> reception.User:
    """The logged-in user: the session in our cookie is checked on every request (401 without one)."""
    return await reception.User.create_with_token(session, request.cookies.get(config.SESSION_COOKIE))


def get_visitor(request: Request) -> reception.User:
    """Whoever has not logged in, or is leaving: nobody checks the cookie."""
    return reception.User.create(credentials=request.cookies.get(config.SESSION_COOKIE))


def get_service_caller(bearer: BearerDep) -> reception.User:
    """Another service of the ecosystem: the service token is checked on every request (401 without it). A user's
    session does not serve as one, and the token does not serve as a session."""
    if bearer is None or not secrets.compare_digest(bearer.credentials.encode(), config.SERVICE_TOKEN.encode()):
        raise exceptions.NotAuthenticated('the service token is missing or wrong')
    return reception.User.create()


MeDep = Annotated[reception.User, Depends(get_me)]
VisitorDep = Annotated[reception.User, Depends(get_visitor)]
ServiceDep = Annotated[reception.User, Depends(get_service_caller)]

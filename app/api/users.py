from fastapi import APIRouter, status

from app.api import camel, dependencies
from app.core import database
from app.schemas import user

router = APIRouter(prefix='/users', tags=['users'])


@router.post('', status_code=status.HTTP_201_CREATED)
async def sign_up(body: user.SignUpInput, visitor: dependencies.VisitorDep, session: database.SessionDep):
    """Public. Afterwards the front logs in (POST /auth/login) with the same email and password."""
    return camel.to_camel(await visitor.sign_up(session, body.model_dump()))


@router.get('/me')
async def get_me(me: dependencies.MeDep):
    return camel.to_camel(me.get_profile())

from fastapi import APIRouter

from app.api import camel, dependencies
from app.core import database

router = APIRouter(prefix='/users', tags=['users'])


@router.get('/me')
async def get_me(me: dependencies.MeDep, session: database.SessionDep):
    """With the `role`; a patient also gets the `patientId` of their record."""
    return camel.to_camel(await me.get_profile(session))

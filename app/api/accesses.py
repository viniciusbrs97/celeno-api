from fastapi import APIRouter

from app.api import camel, dependencies
from app.core import database

router = APIRouter(prefix='/accesses', tags=['accesses'])


@router.get('')
async def list_accesses(me: dependencies.MeDep, session: database.SessionDep):
    """The last 200 logins and reads of a patient's record, newest first. Only the doctor."""
    return camel.to_camel(await me.list_accesses(session))

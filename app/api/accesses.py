from fastapi import APIRouter

from app.api import camel, dependencies
from app.core import database

router = APIRouter(prefix='/accesses', tags=['accesses'])


@router.get('')
async def list_accesses(me: dependencies.MeDep, session: database.SessionDep):
    """The last 200 of what concerns the doctor: their logins, their patients' logins and the reads of their
    patients' records, newest first. Only a doctor."""
    return camel.to_camel(await me.list_accesses(session))

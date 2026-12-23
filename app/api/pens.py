from fastapi import APIRouter, status

from app.api import camel, dependencies
from app.core import database
from app.schemas import pen

router = APIRouter(prefix='/pens', tags=['pens'])

# The doctor's catalog: `403 not-allowed` for a patient.


@router.get('')
async def list_pens(me: dependencies.MeDep, session: database.SessionDep):
    return camel.to_camel(await me.list_pens(session))


@router.post('', status_code=status.HTTP_201_CREATED)
async def register_pen(body: pen.PenInput, me: dependencies.MeDep, session: database.SessionDep):
    """The doses come back in order, without repeats. `409 pen-brand-taken`, ignoring case."""
    return camel.to_camel(await me.register_pen(session, body.model_dump()))


@router.put('/{pen_id}')
async def edit_pen(pen_id: int, body: pen.PenInput, me: dependencies.MeDep, session: database.SessionDep):
    return camel.to_camel(await me.edit_pen(session, pen_id, body.model_dump()))


@router.delete('/{pen_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_pen(pen_id: int, me: dependencies.MeDep, session: database.SessionDep):
    """Always allowed: the follow-ups keep their copy of the brand and the dose."""
    await me.delete_pen(session, pen_id)

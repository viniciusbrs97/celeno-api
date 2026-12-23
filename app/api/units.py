from fastapi import APIRouter

from app.api import camel, dependencies
from app.core import database
from app.schemas import unit

router = APIRouter(prefix='/units', tags=['units'])


@router.get('/{unit_id}')
async def get_unit(unit_id: int, me: dependencies.MeDep, session: database.SessionDep):
    return camel.to_camel(await me.get_unit(session, unit_id))


@router.put('/{unit_id}')
async def edit_unit(unit_id: int, body: unit.UnitInput, me: dependencies.MeDep, session: database.SessionDep):
    """Replaces the unit with the same payload as POST: a field left out is cleared."""
    return camel.to_camel(await me.edit_unit(session, unit_id, body.model_dump()))

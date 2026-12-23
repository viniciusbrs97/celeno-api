from fastapi import APIRouter, status

from app.api import camel, dependencies
from app.core import database
from app.schemas import follow_up

router = APIRouter(prefix='/follow-ups', tags=['follow-ups'])

# Created and listed under /patients/{patient_id}/follow-ups. Only the patient's doctor changes them.


@router.put('/{follow_up_id}')
async def edit_follow_up(follow_up_id: int, body: follow_up.FollowUpInput, me: dependencies.MeDep,
                         session: database.SessionDep):
    """The same payload as POST: `penId: null` clears the pen; leaving penId and doseMg out keeps the saved ones,
    even when the pen or that dose has left the catalog."""
    return camel.to_camel(await me.edit_follow_up(session, follow_up_id, body.model_dump(exclude_unset=True)))


@router.delete('/{follow_up_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_follow_up(follow_up_id: int, me: dependencies.MeDep, session: database.SessionDep):
    await me.delete_follow_up(session, follow_up_id)

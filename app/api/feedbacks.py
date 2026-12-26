from fastapi import APIRouter, status

from app.api import camel, dependencies
from app.core import database
from app.schemas import feedback

router = APIRouter(prefix='/feedbacks', tags=['feedbacks'])


@router.post('', status_code=status.HTTP_201_CREATED)
async def send_feedback(body: feedback.FeedbackInput, me: dependencies.MeDep, session: database.SessionDep):
    """`{id, rating, comment, createdAt}`. Only a doctor or a patient (`403 not-allowed`); a blank comment is null."""
    return camel.to_camel(await me.send_feedback(session, body.model_dump()))


@router.get('')
async def list_feedbacks(me: dependencies.MeDep, session: database.SessionDep):
    """The last 200, newest first, each with the author's `name` and `role`. Only the admin (`403 not-allowed`)."""
    return camel.to_camel(await me.list_feedbacks(session))

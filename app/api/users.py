from fastapi import APIRouter

from app.api import camel, dependencies

router = APIRouter(prefix='/users', tags=['users'])


@router.get('/me')
async def get_me(me: dependencies.MeDep):
    return camel.to_camel(me.get_profile())

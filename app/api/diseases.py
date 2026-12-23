from fastapi import APIRouter, status

from app.api import camel, dependencies
from app.core import database
from app.schemas import disease

router = APIRouter(prefix='/diseases', tags=['diseases'])

# The doctor's list: `403 not-allowed` for a patient.


@router.get('')
async def list_diseases(me: dependencies.MeDep, session: database.SessionDep):
    """In CID order."""
    return camel.to_camel(await me.list_diseases(session))


@router.post('', status_code=status.HTTP_201_CREATED)
async def register_disease(body: disease.DiseaseInput, me: dependencies.MeDep, session: database.SessionDep):
    """The CID is trimmed and in capitals. `422 invalid-cid`: not like E66 or K76.0. `409 cid-taken`, and
    `409 disease-name-taken` ignoring case."""
    return camel.to_camel(await me.register_disease(session, body.model_dump()))


@router.put('/{disease_id}')
async def edit_disease(disease_id: int, body: disease.DiseaseInput, me: dependencies.MeDep,
                       session: database.SessionDep):
    return camel.to_camel(await me.edit_disease(session, disease_id, body.model_dump()))


@router.delete('/{disease_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_disease(disease_id: int, me: dependencies.MeDep, session: database.SessionDep):
    await me.delete_disease(session, disease_id)

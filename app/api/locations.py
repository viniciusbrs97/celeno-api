from typing import Annotated

from fastapi import APIRouter, Path

from app.api import camel, dependencies
from app.core import database

router = APIRouter(tags=['locations'])


@router.get('/countries')
async def list_countries(me: dependencies.MeDep, session: database.SessionDep):
    """Countries by name; `code` is the ISO 3166-1 code (BR)."""
    return camel.to_camel(await me.list_countries(session))


@router.get('/countries/{code}/states')
async def list_states(code: str, me: dependencies.MeDep, session: database.SessionDep):
    """The states of a country by name (`/countries/BR/states`: the 27 UFs)."""
    return camel.to_camel(await me.list_states(session, code))


@router.get('/countries/{code}/states/{abbreviation}/cities')
async def list_cities(code: str, abbreviation: str, me: dependencies.MeDep, session: database.SessionDep):
    """The cities of a state by name (`/countries/BR/states/MT/cities`), with their IBGE codes."""
    return camel.to_camel(await me.list_cities(session, code, abbreviation))


@router.get('/ceps/{cep}')
async def find_address(cep: Annotated[str, Path(pattern=r'^\d{5}-?\d{3}$')], me: dependencies.MeDep):
    """The address of a CEP (with or without the dash), to fill a form."""
    return camel.to_camel(await me.find_address(cep))

from fastapi import APIRouter, status

from app.api import camel, dependencies
from app.core import database
from app.schemas import customer, unit

router = APIRouter(prefix='/customers', tags=['customers'])


@router.get('')
async def list_customers(me: dependencies.MeDep, session: database.SessionDep):
    return camel.to_camel(await me.list_customers(session))


@router.post('', status_code=status.HTTP_201_CREATED)
async def register_customer(body: customer.CustomerInput, me: dependencies.MeDep, session: database.SessionDep):
    """A new customer. `address.state` must be a UF of `GET /countries/BR/states` (`422 state-not-found`) and
    `address.city` one of its cities (`422 city-not-found`)."""
    return camel.to_camel(await me.register_customer(session, body.model_dump()))


@router.get('/{customer_id}')
async def get_customer(customer_id: int, me: dependencies.MeDep, session: database.SessionDep):
    return camel.to_camel(await me.get_customer(session, customer_id))


@router.put('/{customer_id}')
async def edit_customer(customer_id: int, body: customer.CustomerInput, me: dependencies.MeDep,
                        session: database.SessionDep):
    """Replaces the customer with the same payload as POST: a field left out is cleared."""
    return camel.to_camel(await me.edit_customer(session, customer_id, body.model_dump()))


@router.delete('/{customer_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_customer(customer_id: int, me: dependencies.MeDep, session: database.SessionDep,
                          confirmed: bool = False):
    """Deletes the customer and its units. With units and without `confirmed`, `409 deletion-needs-confirmation`
    and the body tells which ones would go."""
    await me.delete_customer(session, customer_id, confirmed)


@router.get('/{customer_id}/units')
async def list_units(customer_id: int, me: dependencies.MeDep, session: database.SessionDep):
    return camel.to_camel(await me.list_units(session, customer_id))


@router.post('/{customer_id}/units', status_code=status.HTTP_201_CREATED)
async def register_unit(customer_id: int, body: unit.UnitInput, me: dependencies.MeDep,
                        session: database.SessionDep):
    """A new unit. `state` and `city` are optional, and must be ours when told."""
    return camel.to_camel(await me.register_unit(session, customer_id, body.model_dump()))

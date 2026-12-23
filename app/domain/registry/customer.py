from typing import Any, Self

from sqlalchemy.ext.asyncio import AsyncSession

from app import exceptions, models
from app.domain import base, services
from app.domain.registry import units


class CustomerEntity(base.BaseEntity):
    repository = models.Customer
    columns = ('person_type', 'name', 'trade_name', 'code', 'email', 'phone', 'address')

    def __init__(self, person_type: str, name: str, trade_name: str | None = None, code: str | None = None,
                 email: str | None = None, phone: str | None = None, address: dict[str, Any] | None = None,
                 instance: models.Customer | None = None):
        super().__init__(instance)
        self._person_type = person_type
        self._name = name
        self._trade_name = trade_name
        self._code = code
        self._email = email
        self._phone = phone
        self._address = address

    @classmethod
    async def create_with_id(cls, session: AsyncSession, id: int) -> Self:
        instance = await models.Customer.find_by_id(session, id)
        if instance is None:
            raise exceptions.CustomerNotFound(f'customer {id} not found')
        return cls.create_with_instance(instance)

    @property
    def person_type(self) -> str:
        return self._person_type

    @property
    def name(self) -> str:
        return self._name

    @property
    def trade_name(self) -> str | None:
        return self._trade_name

    @property
    def code(self) -> str | None:
        return self._code

    @property
    def email(self) -> str | None:
        return self._email

    @property
    def phone(self) -> str | None:
        return self._phone

    @property
    def address(self) -> dict[str, Any] | None:
        return self._address

    async def _check(self, session: AsyncSession) -> None:
        """No two live customers share a code, and the address' state and city must be ours, kept as we write them."""
        await self._check_code(session)
        await self._check_address(session)

    async def _check_code(self, session: AsyncSession) -> None:
        if not self.code:
            return
        found = await models.Customer.find_by_code(session, self.code)
        if found is not None and found.id != self.id:
            raise exceptions.CustomerCodeTaken(f'code {self.code} is already another customer\'s')

    async def _check_address(self, session: AsyncSession) -> None:
        """Raises StateNotFound or CityNotFound (a city of another state included). The worldwide context answers
        where a place is: the customer only asks."""
        if self.address is None:
            return
        state_factory = services.WorldwideService.get_a_state_factory()
        state = await state_factory.create_with_abbreviation(session, self.address['state'])
        city = await state.find_city(session, self.address['city'])
        self._address = self.address | {'state': state.abbreviation, 'city': city.name}

    async def create_unit(self, session: AsyncSession, data: dict[str, Any]) -> units.UnitEntity:
        unit = await units.UnitEntity.create(session, data | {'customer_id': self.id})
        await unit.save(session)
        return unit

    async def find_unit(self, session: AsyncSession, unit_id: int) -> units.UnitEntity:
        """A unit of another customer is refused: the id in the path is not enough to reach it."""
        unit = await units.UnitEntity.create_with_id(session, unit_id)
        if unit.customer_id != self.id:
            raise exceptions.UnitNotInCustomer(f'unit {unit_id} is not of customer {self.id}')
        return unit

    async def listing_units(self, session: AsyncSession, credentials: Any) -> list[dict[str, Any]]:
        # credentials: who is asking; it will narrow what the user may see.
        instances = await models.Unit.find_by_customer(session, self.id)
        return [units.UnitEntity.create_with_instance(instance).to_dict() for instance in instances]

    async def delete_with_units(self, session: AsyncSession, confirmed: bool) -> None:
        """Deleting a customer takes its units along: it happens only once confirmed, and the units say what would
        go."""
        found = await models.Unit.find_by_customer(session, self.id)
        if found and not confirmed:
            raise exceptions.DeletionNeedsConfirmation([{'id': unit.id, 'name': unit.name} for unit in found])
        for instance in found:
            await units.UnitEntity.create_with_instance(instance).delete(session)
        await self.delete(session)

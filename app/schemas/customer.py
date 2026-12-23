from typing import Literal

from pydantic import Field as Constraint

from app.schemas import base

EMAIL = r'^[^@\s]+@[^@\s]+\.[^@\s]+$'
PHONE = r'^\d{10,11}$'  # DDD + number, digits only


class AddressInput(base.CamelInput):
    zip_code: str = Constraint(pattern=r'^\d{8}$')
    street: str | None = Constraint(None, max_length=255)
    number: str | None = Constraint(None, max_length=20)  # text: "km 742", "s/n"
    complement: str | None = Constraint(None, max_length=255)
    district: str | None = Constraint(None, max_length=255)
    city: str = Constraint(min_length=1, max_length=255)  # a city of the state, checked against ours
    state: str = Constraint(pattern=r'^[A-Za-z]{2}$')  # a UF, checked against our states table


class CustomerInput(base.CamelInput):
    person_type: Literal['individual', 'company']
    name: str = Constraint(min_length=1, max_length=255)
    trade_name: str | None = Constraint(None, max_length=255)
    code: str | None = Constraint(None, max_length=50)
    email: str | None = Constraint(None, max_length=255, pattern=EMAIL)
    phone: str | None = Constraint(None, pattern=PHONE)
    address: AddressInput | None = None

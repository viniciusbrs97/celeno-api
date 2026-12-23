from pydantic import Field as Constraint

from app.schemas import base
from app.schemas.customer import EMAIL


class SignUpInput(base.CamelInput):
    name: str = Constraint(min_length=1, max_length=255)
    email: str = Constraint(max_length=255, pattern=EMAIL)
    # The length is the identity provider's policy (422 invalid-password); here only the obvious.
    password: str = Constraint(min_length=1)


class LogInInput(base.CamelInput):
    email: str = Constraint(max_length=255, pattern=EMAIL)
    password: str = Constraint(min_length=1)

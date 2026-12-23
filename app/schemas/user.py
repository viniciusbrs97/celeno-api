from pydantic import Field as Constraint

from app.schemas import base


class LogInInput(base.CamelInput):
    email: str = Constraint(max_length=255, pattern=base.EMAIL)
    password: str = Constraint(min_length=1)

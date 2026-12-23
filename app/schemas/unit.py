from pydantic import Field as Constraint

from app.schemas import base


class UnitInput(base.CamelInput):
    name: str = Constraint(min_length=1, max_length=255)
    code: str | None = Constraint(None, max_length=50)
    # Either both or neither: a unit says where it is, or says nothing. The entity checks the pair is ours.
    city: str | None = Constraint(None, max_length=100)
    state: str | None = Constraint(None, pattern=r'^[A-Za-z]{2}$')

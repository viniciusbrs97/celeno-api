from decimal import Decimal
from typing import Annotated

from pydantic import Field as Constraint

from app.schemas import base

DOSE_MG = Annotated[Decimal, Constraint(gt=0, le=50, decimal_places=2)]


class PenInput(base.CamelInput):
    brand: str = Constraint(min_length=1, max_length=100, pattern=r'\S')
    doses_mg: list[DOSE_MG] = Constraint(min_length=1)

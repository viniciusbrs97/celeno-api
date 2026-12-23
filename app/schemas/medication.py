from decimal import Decimal
from typing import Annotated, Literal

from pydantic import Field as Constraint

from app.models import medication
from app.schemas import base

CONCENTRATION = Annotated[Decimal, Constraint(gt=0, le=Decimal('99999.99'), decimal_places=2)]
Route = Literal[medication.ROUTES]
Unit = Literal[medication.UNITS]


class MedicationInput(base.CamelInput):
    """A pen takes neither route nor unit (subcutaneous, in mg); a general medication needs the route, and the unit
    when it has concentrations."""
    category: Literal['pen', 'general']
    name: str = Constraint(min_length=1, max_length=100, pattern=r'\S')
    route: Route | None = None
    unit: Unit | None = None
    concentrations: list[CONCENTRATION] = Constraint(default_factory=list)

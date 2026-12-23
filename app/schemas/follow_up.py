import datetime
from decimal import Decimal
from typing import Self

from pydantic import Field as Constraint
from pydantic import model_validator

from app.schemas import base, medication


class FollowUpInput(base.CamelInput):
    date: datetime.date  # not in the future: the domain says so (422 follow-up-date-in-future)
    weight_kg: Decimal = Constraint(ge=20, le=400, decimal_places=1)
    # A pen of the catalog and one of its doses, both or neither.
    pen_id: int | None = None
    dose_mg: medication.CONCENTRATION | None = None  # one the pen comes in: the domain checks it

    @model_validator(mode='after')
    def pen_with_its_dose(self) -> Self:
        if (self.pen_id is None) != (self.dose_mg is None):
            raise ValueError('the pen and its dose come together')
        return self

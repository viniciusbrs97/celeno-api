from decimal import Decimal

from pydantic import Field as Constraint

from app.schemas import base


class PatientInput(base.CamelInput):
    name: str = Constraint(min_length=1, max_length=255)
    email: str | None = Constraint(None, max_length=255, pattern=base.EMAIL)  # none: no invite
    height_m: Decimal = Constraint(ge=Decimal('0.5'), le=Decimal('2.5'), decimal_places=2)
    disease_ids: list[int] = Constraint(default_factory=list)  # from the list of diseases
    medication_ids: list[int] = Constraint(default_factory=list)  # from the list of medications
    nutritionist: bool = False

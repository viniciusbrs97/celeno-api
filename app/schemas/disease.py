from pydantic import Field as Constraint

from app.schemas import base


class DiseaseInput(base.CamelInput):
    cid: str = Constraint(min_length=1, max_length=10)  # the domain checks it is an ICD-10 code
    name: str = Constraint(min_length=1, max_length=255, pattern=r'\S')

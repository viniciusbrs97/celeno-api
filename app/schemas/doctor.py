from pydantic import ConfigDict
from pydantic import Field as Constraint

from app.schemas import base


class DoctorInput(base.CamelInput):
    model_config = ConfigDict(str_strip_whitespace=True)  # the spaces around what the admin typed

    name: str = Constraint(min_length=1, max_length=255, pattern=r'\S')  # as it shows in the system, with the title
    email: str = Constraint(max_length=255, pattern=base.EMAIL)


class AcceptDoctorInviteInput(base.CamelInput):
    # The length is the identity provider's policy (422 invalid-password); here only the obvious.
    password: str = Constraint(min_length=1)

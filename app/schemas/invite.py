from typing import Literal

from pydantic import Field as Constraint

from app.schemas import base


class AcceptInviteInput(base.CamelInput):
    # The length is the identity provider's policy (422 invalid-password); here only the obvious.
    password: str = Constraint(min_length=1)
    consent: Literal[True]  # the term was read and agreed to

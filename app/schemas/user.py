from pydantic import Field as Constraint

from app.schemas import base


class LogInInput(base.CamelInput):
    email: str = Constraint(max_length=255, pattern=base.EMAIL)
    password: str = Constraint(min_length=1)


class ProfileInput(base.CamelInput):
    """One's own data. A new email or a new password changes the login; the current password is always asked."""
    name: str = Constraint(min_length=1, max_length=255, pattern=r'\S')
    email: str = Constraint(max_length=255, pattern=base.EMAIL)
    current_password: str = Constraint(min_length=1)
    new_password: str | None = None  # the minimum length is the provider's rule (422 invalid-password)
    specialty: str | None = Constraint(default=None, max_length=120)  # a doctor's; empty clears it

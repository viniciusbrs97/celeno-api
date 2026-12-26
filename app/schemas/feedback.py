from pydantic import ConfigDict
from pydantic import Field as Constraint

from app.schemas import base


class FeedbackInput(base.CamelInput):
    model_config = ConfigDict(str_strip_whitespace=True)  # a comment of only spaces arrives empty

    rating: int = Constraint(ge=1, le=5, strict=True)  # 4.5 or '5' is not a rating
    # No NUL: the database refuses it, and the refusal would be a 500 instead of a 422.
    comment: str | None = Constraint(default=None, max_length=1000, pattern=r'^[^\x00]*$')

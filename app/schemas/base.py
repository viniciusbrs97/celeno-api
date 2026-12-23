from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

EMAIL = r'^[^@\s]+@[^@\s]+\.[^@\s]+$'


class CamelInput(BaseModel):
    """Request bodies arrive in camelCase (the external contract) and are read in snake_case."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)

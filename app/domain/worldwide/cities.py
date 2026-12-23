from app import models
from app.domain import base


class CityEntity(base.BaseEntity):
    repository = models.City
    hidden_fields = frozenset({'state_id'})

    @property
    def name(self) -> str:
        return self._instance.name

    @property
    def ibge_code(self) -> int | None:
        return self._instance.ibge_code

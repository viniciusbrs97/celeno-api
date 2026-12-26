import uuid
from typing import Any, Self

from sqlalchemy.ext.asyncio import AsyncSession

from app import models
from app.core import config
from app.domain import base


class FeedbackEntity(base.BaseEntity):
    """A doctor's or a patient's opinion of the system: a rating from 1 to 5 and an optional comment. The admin reads
    them, never anything clinical."""

    repository = models.Feedback
    columns = ('user_id', 'rating', 'comment')
    hidden_fields = frozenset({'user_id'})

    def __init__(self, user_id: uuid.UUID, rating: int, comment: str | None = None,
                 instance: models.Feedback | None = None):
        super().__init__(instance)
        self._user_id = user_id
        self._rating = rating
        self._comment = comment or None  # a blank comment is no comment

    @classmethod
    async def create_all_latest(cls, session: AsyncSession) -> list[Self]:
        """Newest first, only the last FEEDBACKS_SHOWN."""
        return [cls.create_with_instance(instance)
                for instance in await models.Feedback.find_latest(session, config.FEEDBACKS_SHOWN)]

    def to_admin_dict(self) -> dict[str, Any]:
        """With who wrote it, by their current name, and as what."""
        author = self._instance.user
        return self.to_dict() | {'name': author.name, 'role': author.role}

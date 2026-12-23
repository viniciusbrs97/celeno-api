import uuid

from sqlalchemy import CheckConstraint, Index, String, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from app.models import base


class User(base.TimestampMixin, base.Base):
    """Who uses the system. This table is the source of truth: the identity provider keeps only the login (email),
    the password and the sessions, and is reached through `auth_id`. Swapping providers means rewriting the
    connection and remapping `auth_id`; nothing pointing at `users.id` changes."""

    __tablename__ = 'users'
    # Email is unique ignoring case.
    __table_args__ = (
        Index('uq_users_email', text('lower(email)'), unique=True),
        CheckConstraint("role IN ('doctor', 'patient')", name='ck_users_role'),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    auth_id: Mapped[uuid.UUID] = mapped_column(unique=True)  # identity id in the identity provider
    name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10))  # 'doctor' or 'patient'
    specialty: Mapped[str | None] = mapped_column(String(120))  # a doctor's, under the brand in the header

    @classmethod
    async def find_by_auth_id(cls, session: AsyncSession, auth_id: uuid.UUID) -> 'User | None':
        return await session.scalar(select(cls).where(cls.auth_id == auth_id))

    @classmethod
    async def find_by_email(cls, session: AsyncSession, email: str) -> 'User | None':
        """The user with this email, ignoring case."""
        stmt = select(cls).where(func.lower(cls.email) == email.lower())
        return await session.scalar(stmt)

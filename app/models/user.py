import uuid
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, String, func, select, text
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
        CheckConstraint("role IN ('admin', 'doctor', 'patient')", name='ck_users_role'),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # The identity id in the identity provider; none for a doctor invited who has not accepted yet.
    auth_id: Mapped[uuid.UUID | None] = mapped_column(unique=True)
    name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(10))  # 'admin', 'doctor' or 'patient'
    # A doctor's invite, one at a time: a new one replaces it. Only the hash of the token is kept.
    invite_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    invite_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @classmethod
    async def find_by_auth_id(cls, session: AsyncSession, auth_id: uuid.UUID) -> 'User | None':
        return await session.scalar(select(cls).where(cls.auth_id == auth_id))

    @classmethod
    async def find_by_email(cls, session: AsyncSession, email: str) -> 'User | None':
        """The user with this email, ignoring case."""
        stmt = select(cls).where(func.lower(cls.email) == email.lower())
        return await session.scalar(stmt)

    @classmethod
    async def find_by_invite_hash(cls, session: AsyncSession, invite_token_hash: str) -> 'User | None':
        return await session.scalar(select(cls).where(cls.invite_token_hash == invite_token_hash))

    @classmethod
    async def find_doctors(cls, session: AsyncSession) -> Sequence['User']:
        """By name, ignoring case."""
        stmt = select(cls).where(cls.role == 'doctor').order_by(func.lower(cls.name), cls.id)
        return (await session.scalars(stmt)).all()

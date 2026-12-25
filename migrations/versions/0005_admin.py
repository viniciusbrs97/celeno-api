"""admin: a third role, who registers the doctors by invite link; a doctor invited has no identity until accepting

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-25

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0005'
down_revision: str | None = '0004'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint('ck_users_role', 'users', type_='check')
    op.create_check_constraint('ck_users_role', 'users', "role IN ('admin', 'doctor', 'patient')")
    op.alter_column('users', 'auth_id', existing_type=sa.Uuid(), nullable=True)
    op.add_column('users', sa.Column('invite_token_hash', sa.String(length=64), nullable=True))
    op.add_column('users', sa.Column('invite_expires_at', sa.DateTime(timezone=True), nullable=True))
    # The name Postgres gives to an inline UNIQUE, as on patients.invite_token_hash.
    op.create_unique_constraint('users_invite_token_hash_key', 'users', ['invite_token_hash'])


def downgrade() -> None:
    # Neither could exist before: the admins and the doctors who never accepted their invite.
    op.execute("DELETE FROM users WHERE role = 'admin' OR auth_id IS NULL")
    op.drop_constraint('users_invite_token_hash_key', 'users', type_='unique')
    op.drop_column('users', 'invite_expires_at')
    op.drop_column('users', 'invite_token_hash')
    op.alter_column('users', 'auth_id', existing_type=sa.Uuid(), nullable=False)
    op.drop_constraint('ck_users_role', 'users', type_='check')
    op.create_check_constraint('ck_users_role', 'users', "role IN ('doctor', 'patient')")

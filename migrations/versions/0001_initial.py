"""initial schema: the users, the doctor's patients, their follow-ups, the pens and the accesses

Revision ID: 0001
Revises:
Create Date: 2026-12-23

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0001'
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def timestamps() -> list[sa.Column]:
    return [sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())]


def upgrade() -> None:
    op.create_table(
        'users',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('auth_id', sa.Uuid(), nullable=False, unique=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('role', sa.String(length=10), nullable=False),
        *timestamps(),
        sa.CheckConstraint("role IN ('doctor', 'patient')", name='ck_users_role'),
    )
    op.create_index('uq_users_email', 'users', [sa.text('lower(email)')], unique=True)
    op.create_table(
        'patients',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('doctor_id', sa.Uuid(), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True, unique=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=True),
        sa.Column('height_m', sa.Numeric(3, 2), nullable=False),
        sa.Column('conditions', sa.Text(), nullable=False, server_default=''),
        sa.Column('medications', sa.Text(), nullable=False, server_default=''),
        sa.Column('nutritionist', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('consented_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('invite_token_hash', sa.String(length=64), nullable=True, unique=True),
        sa.Column('invite_expires_at', sa.DateTime(timezone=True), nullable=True),
        *timestamps(),
    )
    op.create_table(
        'pens',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('brand', sa.String(length=100), nullable=False),
        sa.Column('doses_mg', postgresql.ARRAY(sa.Numeric(5, 2)), nullable=False),
        *timestamps(),
    )
    op.create_index('uq_pens_brand', 'pens', [sa.text('lower(brand)')], unique=True)
    op.create_table(
        'follow_ups',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('patient_id', sa.Integer(), sa.ForeignKey('patients.id', ondelete='CASCADE'), nullable=False),
        sa.Column('date', sa.Date(), nullable=False),
        sa.Column('weight_kg', sa.Numeric(5, 1), nullable=False),
        sa.Column('pen_brand', sa.String(length=100), nullable=True),
        sa.Column('pen_dose_mg', sa.Numeric(5, 2), nullable=True),
        *timestamps(),
        sa.UniqueConstraint('patient_id', 'date', name='uq_follow_ups_patient_date'),
        sa.CheckConstraint('(pen_brand IS NULL) = (pen_dose_mg IS NULL)', name='ck_follow_ups_pen'),
    )
    op.create_table(
        'accesses',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Uuid(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('action', sa.String(length=20), nullable=False),
        sa.Column('patient_id', sa.Integer(), sa.ForeignKey('patients.id', ondelete='CASCADE'), nullable=True),
        sa.Column('at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("action IN ('login', 'patient-read')", name='ck_accesses_action'),
    )


def downgrade() -> None:
    op.drop_table('accesses')
    op.drop_table('follow_ups')
    op.drop_index('uq_pens_brand', table_name='pens')
    op.drop_table('pens')
    op.drop_table('patients')
    op.drop_index('uq_users_email', table_name='users')
    op.drop_table('users')

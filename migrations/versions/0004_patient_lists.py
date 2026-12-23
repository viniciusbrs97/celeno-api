"""patient lists: the record picks its diseases and medications from the doctor's lists, no more free text

The system is not live yet: the free text goes without a copy.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-23

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0004'
down_revision: str | None = '0003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'patient_diseases',
        sa.Column('patient_id', sa.Integer(), sa.ForeignKey('patients.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('disease_id', sa.Integer(), sa.ForeignKey('diseases.id', ondelete='RESTRICT'), primary_key=True),
    )
    op.create_table(
        'patient_medications',
        sa.Column('patient_id', sa.Integer(), sa.ForeignKey('patients.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('medication_id', sa.Integer(), sa.ForeignKey('medications.id', ondelete='RESTRICT'),
                  primary_key=True),
    )
    op.drop_column('patients', 'conditions')
    op.drop_column('patients', 'medications')


def downgrade() -> None:
    op.add_column('patients', sa.Column('conditions', sa.Text(), nullable=False, server_default=''))
    op.add_column('patients', sa.Column('medications', sa.Text(), nullable=False, server_default=''))
    op.drop_table('patient_medications')
    op.drop_table('patient_diseases')

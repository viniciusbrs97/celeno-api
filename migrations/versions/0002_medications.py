"""medications: the pens become one of two categories, next to general medications with their route and unit

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-23

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0002'
down_revision: str | None = '0001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# As they were in this revision; a migration never follows the models.
ROUTES = ('subcutaneous', 'oral_drops', 'oral_tablets', 'intramuscular', 'transdermal', 'sublingual', 'intravenous',
          'topical')
UNITS = ('mg', 'mcg', 'mg/mL', 'UI', 'mcg/h', '%')


def timestamps() -> list[sa.Column]:
    return [sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())]


def one_of(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


def upgrade() -> None:
    op.create_table(
        'medications',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('category', sa.String(length=10), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('route', sa.String(length=20), nullable=False),
        sa.Column('unit', sa.String(length=10), nullable=True),
        sa.Column('concentrations', postgresql.ARRAY(sa.Numeric(7, 2)), nullable=False, server_default='{}'),
        *timestamps(),
        sa.CheckConstraint("category IN ('pen', 'general')", name='ck_medications_category'),
        sa.CheckConstraint(one_of('route', ROUTES), name='ck_medications_route'),
        sa.CheckConstraint(one_of('unit', UNITS), name='ck_medications_unit'),
    )
    op.create_index('uq_medications_name_route', 'medications', [sa.text('lower(name)'), 'route'], unique=True)
    # The follow-ups keep their own copy of the brand and dose, so they need nothing from here.
    op.execute("INSERT INTO medications (category, name, route, unit, concentrations, created_at, updated_at) "
               "SELECT 'pen', brand, 'subcutaneous', 'mg', doses_mg, created_at, updated_at FROM pens ORDER BY id")
    op.drop_index('uq_pens_brand', table_name='pens')
    op.drop_table('pens')


def downgrade() -> None:
    op.create_table(
        'pens',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('brand', sa.String(length=100), nullable=False),
        sa.Column('doses_mg', postgresql.ARRAY(sa.Numeric(5, 2)), nullable=False),
        *timestamps(),
    )
    op.create_index('uq_pens_brand', 'pens', [sa.text('lower(brand)')], unique=True)
    # Only the pens go back: the general medications did not exist before.
    op.execute("INSERT INTO pens (brand, doses_mg, created_at, updated_at) "
               "SELECT name, concentrations, created_at, updated_at FROM medications WHERE category = 'pen' ORDER BY id")
    op.drop_index('uq_medications_name_route', table_name='medications')
    op.drop_table('medications')

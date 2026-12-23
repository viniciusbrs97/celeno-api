"""initial schema, with the reference places

Revision ID: 0001
Revises:
Create Date: 2026-12-23

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0001'
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Reference data: places come with the migrations, never from the API. A handful of states and cities is enough for
# start; load the whole IBGE list in a migration of its own.
STATES = [('MT', 'Mato Grosso'), ('SP', 'São Paulo'), ('PR', 'Paraná')]
CITIES = [('MT', 'Sorriso', 5107925), ('MT', 'Lucas do Rio Verde', 5105259), ('MT', 'Cuiabá', 5103403),
          ('SP', 'São Paulo', 3550308), ('SP', 'Campinas', 3509502),
          ('PR', 'Curitiba', 4106902), ('PR', 'Londrina', 4113700)]


def upgrade() -> None:
    op.create_table(
        'countries',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('code', sa.String(length=2), nullable=False, unique=True),
        sa.Column('name', sa.String(length=100), nullable=False),
    )
    op.create_table(
        'states',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('country_id', sa.Integer(), sa.ForeignKey('countries.id'), nullable=False),
        sa.Column('abbreviation', sa.String(length=3), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.UniqueConstraint('country_id', 'abbreviation'),
    )
    op.create_table(
        'cities',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('state_id', sa.Integer(), sa.ForeignKey('states.id'), nullable=False, index=True),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('ibge_code', sa.Integer(), nullable=True, unique=True),
    )
    op.create_table(
        'users',
        sa.Column('id', sa.Uuid(), primary_key=True),
        sa.Column('auth_id', sa.Uuid(), nullable=False, unique=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('deleted', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('uq_users_email_active', 'users', [sa.text('lower(email)')], unique=True,
                    postgresql_where=sa.text('NOT deleted'))
    op.create_table(
        'customers',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('person_type', sa.String(length=10), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('trade_name', sa.String(length=255), nullable=True),
        sa.Column('code', sa.String(length=50), nullable=True),
        sa.Column('email', sa.String(length=255), nullable=True),
        sa.Column('phone', sa.String(length=20), nullable=True),
        sa.Column('address', sa.dialects.postgresql.JSONB(none_as_null=True), nullable=True),
        sa.Column('deleted', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("person_type IN ('individual', 'company')", name='ck_customers_person_type'),
    )
    op.create_table(
        'units',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('customer_id', sa.Integer(), sa.ForeignKey('customers.id'), nullable=False, index=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('code', sa.String(length=50), nullable=True),
        sa.Column('city', sa.String(length=100), nullable=True),
        sa.Column('state', sa.String(length=3), nullable=True),
        sa.Column('deleted', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    _load_places()


def _load_places() -> None:
    connection = op.get_bind()
    country_id = connection.execute(
        sa.text("INSERT INTO countries (code, name) VALUES ('BR', 'Brasil') RETURNING id")).scalar_one()
    state_ids = {}
    for abbreviation, name in STATES:
        state_ids[abbreviation] = connection.execute(
            sa.text('INSERT INTO states (country_id, abbreviation, name) VALUES (:country, :abbr, :name) '
                    'RETURNING id'),
            {'country': country_id, 'abbr': abbreviation, 'name': name}).scalar_one()
    for abbreviation, name, ibge_code in CITIES:
        connection.execute(
            sa.text('INSERT INTO cities (state_id, name, ibge_code) VALUES (:state, :name, :ibge)'),
            {'state': state_ids[abbreviation], 'name': name, 'ibge': ibge_code})


def downgrade() -> None:
    op.drop_table('units')
    op.drop_table('customers')
    op.drop_index('uq_users_email_active', table_name='users')
    op.drop_table('users')
    op.drop_table('cities')
    op.drop_table('states')
    op.drop_table('countries')

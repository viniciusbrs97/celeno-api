"""diseases: the doctor's list of CID and name, starting with the common ones in weight follow-up

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-23

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '0003'
down_revision: str | None = '0002'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COMMON = [
    ('E66', 'Obesidade'),
    ('E11', 'Diabetes mellitus tipo 2'),
    ('I10', 'Hipertensão arterial essencial'),
    ('E78', 'Dislipidemia'),
    ('K76.0', 'Esteatose hepática'),
    ('G47.3', 'Apneia do sono'),
    ('E03.9', 'Hipotireoidismo'),
    ('E28.2', 'Síndrome dos ovários policísticos'),
    ('K21', 'Doença do refluxo gastroesofágico'),
    ('F32', 'Depressão'),
    ('F41', 'Ansiedade'),
    ('M17', 'Artrose do joelho'),
]


def upgrade() -> None:
    diseases = op.create_table(
        'diseases',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('cid', sa.String(length=10), nullable=False, unique=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('uq_diseases_name', 'diseases', [sa.text('lower(name)')], unique=True)
    op.bulk_insert(diseases, [{'cid': cid, 'name': name} for cid, name in COMMON])


def downgrade() -> None:
    op.drop_index('uq_diseases_name', table_name='diseases')
    op.drop_table('diseases')

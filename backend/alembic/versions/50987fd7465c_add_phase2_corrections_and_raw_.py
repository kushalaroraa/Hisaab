"""add_phase2_corrections_and_raw_extracted_data

Revision ID: 50987fd7465c
Revises: 0001_initial_schema
Create Date: 2026-11-22 00:35:23.949222

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '50987fd7465c'
down_revision: Union[str, Sequence[str], None] = '0001_initial_schema'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'invoice_correction_history' not in tables:
        op.create_table('invoice_correction_history',
            sa.Column('id', sa.String(length=36), nullable=False),
            sa.Column('invoice_id', sa.String(length=36), nullable=False),
            sa.Column('user_id', sa.String(length=36), nullable=False),
            sa.Column('field_name', sa.String(length=100), nullable=False),
            sa.Column('old_value', sa.Text(), nullable=True),
            sa.Column('new_value', sa.Text(), nullable=True),
            sa.Column('reason', sa.String(length=255), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(['invoice_id'], ['invoices.id'], ),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
            sa.PrimaryKeyConstraint('id')
        )
        op.create_index(op.f('ix_invoice_correction_history_invoice_id'), 'invoice_correction_history', ['invoice_id'], unique=False)
        op.create_index(op.f('ix_invoice_correction_history_user_id'), 'invoice_correction_history', ['user_id'], unique=False)

    if 'invoices' in tables:
        cols = [c['name'] for c in inspector.get_columns('invoices')]
        if 'raw_extracted_data' not in cols:
            op.add_column('invoices', sa.Column('raw_extracted_data', sa.Text(), nullable=True))
        if 'has_user_corrections' not in cols:
            op.add_column('invoices', sa.Column('has_user_corrections', sa.Boolean(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('invoices', 'has_user_corrections')
    op.drop_column('invoices', 'raw_extracted_data')
    op.drop_index(op.f('ix_invoice_correction_history_user_id'), table_name='invoice_correction_history')
    op.drop_index(op.f('ix_invoice_correction_history_invoice_id'), table_name='invoice_correction_history')
    op.drop_table('invoice_correction_history')

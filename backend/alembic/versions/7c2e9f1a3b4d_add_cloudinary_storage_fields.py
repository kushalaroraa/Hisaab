"""add_cloudinary_storage_fields

Revision ID: 7c2e9f1a3b4d
Revises: 50987fd7465c
Create Date: 2026-12-02 12:20:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '7c2e9f1a3b4d'
down_revision: Union[str, Sequence[str], None] = '50987fd7465c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add persistent Cloudinary storage metadata columns to invoices."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    if 'invoices' in tables:
        cols = {c['name'] for c in inspector.get_columns('invoices')}
        if 'storage_provider' not in cols:
            op.add_column(
                'invoices',
                sa.Column('storage_provider', sa.String(length=30), nullable=False, server_default='local'),
            )
        if 'cloudinary_public_id' not in cols:
            op.add_column('invoices', sa.Column('cloudinary_public_id', sa.String(length=255), nullable=True))
        if 'cloudinary_secure_url' not in cols:
            op.add_column('invoices', sa.Column('cloudinary_secure_url', sa.String(length=1000), nullable=True))
        if 'cloudinary_resource_type' not in cols:
            op.add_column('invoices', sa.Column('cloudinary_resource_type', sa.String(length=30), nullable=True))
        if 'file_size' not in cols:
            op.add_column('invoices', sa.Column('file_size', sa.Integer(), nullable=True))


def downgrade() -> None:
    """Remove Cloudinary storage metadata columns from invoices."""
    op.drop_column('invoices', 'file_size')
    op.drop_column('invoices', 'cloudinary_resource_type')
    op.drop_column('invoices', 'cloudinary_secure_url')
    op.drop_column('invoices', 'cloudinary_public_id')
    op.drop_column('invoices', 'storage_provider')

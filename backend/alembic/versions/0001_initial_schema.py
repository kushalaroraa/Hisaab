"""initial_schema_core_tables

Revision ID: 0001_initial_schema
Revises: 
Create Date: 2026-11-22 15:25:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = '0001_initial_schema'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = inspector.get_table_names()

    # 1. users table
    if "users" not in tables:
        op.create_table(
            "users",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("hashed_password", sa.String(length=255), nullable=False),
            sa.Column("full_name", sa.String(length=255), nullable=False),
            sa.Column("business_name", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    # 2. invoices table
    if "invoices" not in tables:
        op.create_table(
            "invoices",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("user_id", sa.String(length=36), nullable=False),
            sa.Column("invoice_number", sa.String(length=100), nullable=True),
            sa.Column("invoice_date", sa.String(length=50), nullable=True),
            sa.Column("due_date", sa.String(length=50), nullable=True),
            sa.Column("invoice_type", sa.String(length=50), nullable=True, server_default="TAX_INVOICE"),
            sa.Column("currency", sa.String(length=10), nullable=True, server_default="INR"),
            sa.Column("vendor_name", sa.String(length=255), nullable=True),
            sa.Column("vendor_address", sa.Text(), nullable=True),
            sa.Column("vendor_gstin", sa.String(length=50), nullable=True),
            sa.Column("vendor_phone", sa.String(length=50), nullable=True),
            sa.Column("vendor_email", sa.String(length=100), nullable=True),
            sa.Column("customer_name", sa.String(length=255), nullable=True),
            sa.Column("customer_address", sa.Text(), nullable=True),
            sa.Column("customer_gstin", sa.String(length=50), nullable=True),
            sa.Column("subtotal", sa.Numeric(precision=12, scale=2), nullable=True, server_default="0.00"),
            sa.Column("discount_amount", sa.Numeric(precision=12, scale=2), nullable=True, server_default="0.00"),
            sa.Column("taxable_amount", sa.Numeric(precision=12, scale=2), nullable=True, server_default="0.00"),
            sa.Column("cgst_amount", sa.Numeric(precision=12, scale=2), nullable=True, server_default="0.00"),
            sa.Column("sgst_amount", sa.Numeric(precision=12, scale=2), nullable=True, server_default="0.00"),
            sa.Column("igst_amount", sa.Numeric(precision=12, scale=2), nullable=True, server_default="0.00"),
            sa.Column("other_charges", sa.Numeric(precision=12, scale=2), nullable=True, server_default="0.00"),
            sa.Column("round_off", sa.Numeric(precision=12, scale=2), nullable=True, server_default="0.00"),
            sa.Column("grand_total", sa.Numeric(precision=12, scale=2), nullable=True, server_default="0.00"),
            sa.Column("processing_status", sa.String(length=50), nullable=True, server_default="COMPLETED"),
            sa.Column("calculation_status", sa.String(length=50), nullable=True, server_default="MATH_CONSISTENT"),
            sa.Column("review_status", sa.String(length=50), nullable=True, server_default="PENDING_REVIEW"),
            sa.Column("overall_confidence", sa.Float(), nullable=True, server_default="0.90"),
            sa.Column("is_demo", sa.Boolean(), nullable=True, server_default=sa.text("false")),
            sa.Column("is_duplicate", sa.Boolean(), nullable=True, server_default=sa.text("false")),
            sa.Column("duplicate_of_id", sa.String(length=36), nullable=True),
            sa.Column("duplicate_reason", sa.Text(), nullable=True),
            sa.Column("original_filename", sa.String(length=255), nullable=True),
            sa.Column("stored_path", sa.String(length=500), nullable=True),
            sa.Column("mime_type", sa.String(length=100), nullable=True),
            sa.Column("page_count", sa.Integer(), nullable=True, server_default="1"),
            sa.Column("file_hash", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("updated_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f("ix_invoices_user_id"), "invoices", ["user_id"], unique=False)
        op.create_index(op.f("ix_invoices_invoice_number"), "invoices", ["invoice_number"], unique=False)
        op.create_index(op.f("ix_invoices_invoice_date"), "invoices", ["invoice_date"], unique=False)
        op.create_index(op.f("ix_invoices_vendor_name"), "invoices", ["vendor_name"], unique=False)
        op.create_index(op.f("ix_invoices_vendor_gstin"), "invoices", ["vendor_gstin"], unique=False)
        op.create_index(op.f("ix_invoices_file_hash"), "invoices", ["file_hash"], unique=False)
        op.create_index(op.f("ix_invoices_is_demo"), "invoices", ["is_demo"], unique=False)

    # 3. invoice_line_items table
    if "invoice_line_items" not in tables:
        op.create_table(
            "invoice_line_items",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("invoice_id", sa.String(length=36), nullable=False),
            sa.Column("item_name", sa.String(length=500), nullable=False),
            sa.Column("hsn_code", sa.String(length=50), nullable=True),
            sa.Column("quantity", sa.Numeric(precision=12, scale=3), nullable=True, server_default="1.0"),
            sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=True, server_default="0.00"),
            sa.Column("discount", sa.Numeric(precision=12, scale=2), nullable=True, server_default="0.00"),
            sa.Column("tax_rate", sa.Numeric(precision=5, scale=2), nullable=True, server_default="18.00"),
            sa.Column("tax_amount", sa.Numeric(precision=12, scale=2), nullable=True, server_default="0.00"),
            sa.Column("line_total", sa.Numeric(precision=12, scale=2), nullable=True, server_default="0.00"),
            sa.Column("confidence", sa.Float(), nullable=True, server_default="0.95"),
            sa.Column("order_index", sa.Integer(), nullable=True, server_default="0"),
            sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f("ix_invoice_line_items_invoice_id"), "invoice_line_items", ["invoice_id"], unique=False)

    # 4. invoice_taxes table
    if "invoice_taxes" not in tables:
        op.create_table(
            "invoice_taxes",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("invoice_id", sa.String(length=36), nullable=False),
            sa.Column("tax_type", sa.String(length=50), nullable=False),
            sa.Column("rate", sa.Numeric(precision=5, scale=2), nullable=True),
            sa.Column("taxable_amount", sa.Numeric(precision=12, scale=2), nullable=True),
            sa.Column("tax_amount", sa.Numeric(precision=12, scale=2), nullable=False, server_default="0.00"),
            sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f("ix_invoice_taxes_invoice_id"), "invoice_taxes", ["invoice_id"], unique=False)

    # 5. invoice_validation_issues table
    if "invoice_validation_issues" not in tables:
        op.create_table(
            "invoice_validation_issues",
            sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
            sa.Column("invoice_id", sa.String(length=36), nullable=False),
            sa.Column("severity", sa.String(length=20), nullable=True, server_default="WARNING"),
            sa.Column("issue_type", sa.String(length=50), nullable=False),
            sa.Column("field_name", sa.String(length=100), nullable=True),
            sa.Column("line_item_index", sa.Integer(), nullable=True),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("extracted_value", sa.String(length=255), nullable=True),
            sa.Column("expected_value", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["invoice_id"], ["invoices.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(op.f("ix_invoice_validation_issues_invoice_id"), "invoice_validation_issues", ["invoice_id"], unique=False)

def downgrade() -> None:
    op.drop_table("invoice_validation_issues")
    op.drop_table("invoice_taxes")
    op.drop_table("invoice_line_items")
    op.drop_table("invoices")
    op.drop_table("users")

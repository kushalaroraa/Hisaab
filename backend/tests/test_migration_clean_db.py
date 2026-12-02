import os
import tempfile
import sqlalchemy as sa
from alembic.config import Config
from alembic import command

def test_alembic_migrations_on_clean_database():
    """Verify Alembic migrations apply cleanly from empty database to head."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        tmp_db_path = tmp.name

    try:
        tmp_db_url = f"sqlite:///{tmp_db_path}"
        engine = sa.create_engine(tmp_db_url)

        # Confirm database is completely empty
        inspector = sa.inspect(engine)
        assert len(inspector.get_table_names()) == 0

        # Configure and execute Alembic migrations on the empty database
        alembic_ini_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "alembic.ini"
        )
        cfg = Config(alembic_ini_path)
        cfg.set_main_option("sqlalchemy.url", tmp_db_url)

        # Run all migrations up to head
        command.upgrade(cfg, "head")

        # Verify all tables were created
        inspector = sa.inspect(engine)
        tables = set(inspector.get_table_names())

        required_tables = {
            "users",
            "invoices",
            "invoice_line_items",
            "invoice_taxes",
            "invoice_validation_issues",
            "invoice_correction_history",
            "alembic_version",
        }
        for table in required_tables:
            assert table in tables, f"Expected table '{table}' to be created by Alembic migrations"

        # Verify columns on invoices table
        invoice_cols = {col["name"] for col in inspector.get_columns("invoices")}
        assert "raw_extracted_data" in invoice_cols
        assert "has_user_corrections" in invoice_cols
        assert "storage_provider" in invoice_cols
        assert "cloudinary_public_id" in invoice_cols
        assert "cloudinary_secure_url" in invoice_cols
        assert "cloudinary_resource_type" in invoice_cols
        assert "file_size" in invoice_cols

    finally:
        if os.path.exists(tmp_db_path):
            os.remove(tmp_db_path)

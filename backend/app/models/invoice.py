import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    Column,
    String,
    Numeric,
    Float,
    Boolean,
    Integer,
    ForeignKey,
    DateTime,
    Text,
)
from sqlalchemy.orm import relationship
from app.core.config import settings
from app.core.database import Base

class Invoice(Base):
    __tablename__ = "invoices"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)

    invoice_number = Column(String(100), nullable=True, index=True)
    invoice_date = Column(String(50), nullable=True, index=True)
    due_date = Column(String(50), nullable=True)
    invoice_type = Column(String(50), default="TAX_INVOICE")
    currency = Column(String(10), default="INR")

    # Vendor details
    vendor_name = Column(String(255), nullable=True, index=True)
    vendor_address = Column(Text, nullable=True)
    vendor_gstin = Column(String(50), nullable=True, index=True)
    vendor_phone = Column(String(50), nullable=True)
    vendor_email = Column(String(100), nullable=True)

    # Customer details
    customer_name = Column(String(255), nullable=True)
    customer_address = Column(Text, nullable=True)
    customer_gstin = Column(String(50), nullable=True)

    # Financial sums (using Numeric to prevent floating-point inaccuracies)
    subtotal = Column(Numeric(12, 2), nullable=True, default=0.00)
    discount_amount = Column(Numeric(12, 2), nullable=True, default=0.00)
    taxable_amount = Column(Numeric(12, 2), nullable=True, default=0.00)
    cgst_amount = Column(Numeric(12, 2), nullable=True, default=0.00)
    sgst_amount = Column(Numeric(12, 2), nullable=True, default=0.00)
    igst_amount = Column(Numeric(12, 2), nullable=True, default=0.00)
    other_charges = Column(Numeric(12, 2), nullable=True, default=0.00)
    round_off = Column(Numeric(12, 2), nullable=True, default=0.00)
    grand_total = Column(Numeric(12, 2), nullable=True, default=0.00)

    # Statuses
    processing_status = Column(String(50), default="COMPLETED")  # UPLOADED, PROCESSING, COMPLETED, FAILED
    calculation_status = Column(String(50), default="MATH_CONSISTENT")  # MATH_CONSISTENT, MATH_DISCREPANCY, INCOMPLETE_DATA
    review_status = Column(String(50), default="PENDING_REVIEW")  # PENDING_REVIEW, HUMAN_CONFIRMED
    overall_confidence = Column(Float, nullable=True, default=0.90)

    # Flags & Isolation
    is_demo = Column(Boolean, default=False, index=True)
    is_duplicate = Column(Boolean, default=False)
    duplicate_of_id = Column(String(36), nullable=True)
    duplicate_reason = Column(Text, nullable=True)

    # Preservation of original OCR and user corrections
    raw_extracted_data = Column(Text, nullable=True)
    has_user_corrections = Column(Boolean, default=False)

    # File metadata & persistent storage reference
    original_filename = Column(String(255), nullable=True)
    stored_path = Column(String(500), nullable=True)
    storage_provider = Column(String(30), nullable=False, default="local", server_default="local")
    cloudinary_public_id = Column(String(255), nullable=True)
    cloudinary_secure_url = Column(String(1000), nullable=True)
    cloudinary_resource_type = Column(String(30), nullable=True)
    file_size = Column(Integer, nullable=True)
    mime_type = Column(String(100), nullable=True)
    page_count = Column(Integer, default=1)
    file_hash = Column(String(64), nullable=True, index=True)

    @property
    def file_url(self) -> Optional[str]:
        """Authenticated API URL for viewing/downloading the original document."""
        if self.cloudinary_public_id or self.cloudinary_secure_url or self.stored_path:
            return f"{settings.API_V1_STR}/invoices/{self.id}/file"
        return None

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    user = relationship("User", back_populates="invoices")
    line_items = relationship("InvoiceLineItem", back_populates="invoice", cascade="all, delete-orphan")
    taxes = relationship("InvoiceTax", back_populates="invoice", cascade="all, delete-orphan")
    validation_issues = relationship("InvoiceValidationIssue", back_populates="invoice", cascade="all, delete-orphan")
    correction_history = relationship("InvoiceCorrectionHistory", back_populates="invoice", cascade="all, delete-orphan")


class InvoiceLineItem(Base):
    __tablename__ = "invoice_line_items"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    invoice_id = Column(String(36), ForeignKey("invoices.id"), nullable=False, index=True)

    item_name = Column(String(500), nullable=False)
    hsn_code = Column(String(50), nullable=True)
    quantity = Column(Numeric(12, 3), default=1.0)
    unit_price = Column(Numeric(12, 2), default=0.00)
    discount = Column(Numeric(12, 2), default=0.00)
    tax_rate = Column(Numeric(5, 2), default=18.00)
    tax_amount = Column(Numeric(12, 2), default=0.00)
    line_total = Column(Numeric(12, 2), default=0.00)
    confidence = Column(Float, default=0.95)
    order_index = Column(Integer, default=0)

    invoice = relationship("Invoice", back_populates="line_items")


class InvoiceTax(Base):
    __tablename__ = "invoice_taxes"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    invoice_id = Column(String(36), ForeignKey("invoices.id"), nullable=False, index=True)

    tax_type = Column(String(50), nullable=False)  # CGST, SGST, IGST, CESS
    rate = Column(Numeric(5, 2), nullable=True)
    taxable_amount = Column(Numeric(12, 2), nullable=True)
    tax_amount = Column(Numeric(12, 2), nullable=False, default=0.00)

    invoice = relationship("Invoice", back_populates="taxes")


class InvoiceValidationIssue(Base):
    __tablename__ = "invoice_validation_issues"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    invoice_id = Column(String(36), ForeignKey("invoices.id"), nullable=False, index=True)

    severity = Column(String(20), default="WARNING")  # ERROR, WARNING, INFO
    issue_type = Column(String(50), nullable=False)
    field_name = Column(String(100), nullable=True)
    line_item_index = Column(Integer, nullable=True)
    message = Column(Text, nullable=False)
    extracted_value = Column(String(255), nullable=True)
    expected_value = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    invoice = relationship("Invoice", back_populates="validation_issues")


class InvoiceCorrectionHistory(Base):
    __tablename__ = "invoice_correction_history"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    invoice_id = Column(String(36), ForeignKey("invoices.id"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)

    field_name = Column(String(100), nullable=False)
    old_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    reason = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    invoice = relationship("Invoice", back_populates="correction_history")
    user = relationship("User")

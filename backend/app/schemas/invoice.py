from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel

class LineItemBase(BaseModel):
    item_name: str
    hsn_code: Optional[str] = None
    quantity: float = 1.0
    unit_price: float = 0.0
    discount: Optional[float] = 0.0
    tax_rate: Optional[float] = 18.0
    tax_amount: Optional[float] = 0.0
    line_total: float = 0.0
    confidence: Optional[float] = 0.95

class LineItemCreate(LineItemBase):
    pass

class LineItemOut(LineItemBase):
    id: str

    class Config:
        from_attributes = True

class TaxBase(BaseModel):
    tax_type: str
    rate: Optional[float] = None
    taxable_amount: Optional[float] = None
    tax_amount: float = 0.0

class TaxOut(TaxBase):
    id: str

    class Config:
        from_attributes = True

class ValidationIssueOut(BaseModel):
    id: Optional[str] = None
    severity: str
    issue_type: str
    field_name: Optional[str] = None
    line_item_index: Optional[int] = None
    message: str
    extracted_value: Optional[str] = None
    expected_value: Optional[str] = None

    class Config:
        from_attributes = True

class CorrectionHistoryOut(BaseModel):
    id: str
    invoice_id: str
    user_id: str
    field_name: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    reason: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class ReprocessRequest(BaseModel):
    force_overwrite_corrections: bool = False

class RecalculatePreviewRequest(BaseModel):
    subtotal: Optional[float] = 0.0
    discount_amount: Optional[float] = 0.0
    taxable_amount: Optional[float] = 0.0
    cgst_amount: Optional[float] = 0.0
    sgst_amount: Optional[float] = 0.0
    igst_amount: Optional[float] = 0.0
    other_charges: Optional[float] = 0.0
    round_off: Optional[float] = 0.0
    grand_total: Optional[float] = 0.0
    line_items: Optional[List[LineItemBase]] = []

class SuggestionOut(BaseModel):
    field_name: str
    suggested_value: float
    formatted_value: str
    reason: str

class RecalculateResponse(BaseModel):
    calculation_status: str
    calculated_grand_total: float
    has_discrepancy: bool
    issues: List[ValidationIssueOut]
    suggestions: List[SuggestionOut] = []

class InvoiceBase(BaseModel):
    invoice_number: Optional[str] = None
    invoice_date: Optional[str] = None
    due_date: Optional[str] = None
    invoice_type: str = "TAX_INVOICE"
    currency: str = "INR"

    vendor_name: Optional[str] = None
    vendor_address: Optional[str] = None
    vendor_gstin: Optional[str] = None
    vendor_phone: Optional[str] = None
    vendor_email: Optional[str] = None

    customer_name: Optional[str] = None
    customer_address: Optional[str] = None
    customer_gstin: Optional[str] = None

    subtotal: Optional[float] = 0.0
    discount_amount: Optional[float] = 0.0
    taxable_amount: Optional[float] = 0.0
    cgst_amount: Optional[float] = 0.0
    sgst_amount: Optional[float] = 0.0
    igst_amount: Optional[float] = 0.0
    other_charges: Optional[float] = 0.0
    round_off: Optional[float] = 0.0
    grand_total: Optional[float] = 0.0

class InvoiceUpdate(InvoiceBase):
    review_status: Optional[str] = None
    calculation_status: Optional[str] = None
    line_items: Optional[List[LineItemBase]] = None

class InvoiceOut(InvoiceBase):
    id: str
    user_id: str
    processing_status: str
    calculation_status: str
    review_status: str
    overall_confidence: Optional[float] = None
    is_demo: bool = False
    is_duplicate: bool = False
    duplicate_of_id: Optional[str] = None
    duplicate_reason: Optional[str] = None

    raw_extracted_data: Optional[str] = None
    has_user_corrections: bool = False

    original_filename: Optional[str] = None
    storage_provider: Optional[str] = None
    mime_type: Optional[str] = None
    page_count: int = 1
    file_url: Optional[str] = None

    line_items: List[LineItemOut] = []
    taxes: List[TaxOut] = []
    validation_issues: List[ValidationIssueOut] = []
    correction_history: List[CorrectionHistoryOut] = []

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

from sqlalchemy.orm import Session
from app.models.invoice import Invoice, InvoiceLineItem, InvoiceTax, InvoiceValidationIssue

def seed_demo_invoices(db: Session, user_id: str):
    """Creates isolated realistic demo invoices clearly marked with is_demo=True."""
    # Check if demo invoices already exist for this user
    existing = db.query(Invoice).filter(Invoice.user_id == user_id, Invoice.is_demo == True).count()
    if existing > 0:
        return existing

    # 1. Consistent Invoice
    inv1 = Invoice(
        user_id=user_id,
        invoice_number="INV-2024-089",
        invoice_date="2024-11-12",
        due_date="2024-11-26",
        invoice_type="TAX_INVOICE",
        currency="INR",
        vendor_name="Apex Tech Solutions Pvt Ltd",
        vendor_address="Plot 42, Sector 18, Udyog Vihar, Gurugram, Haryana - 122015",
        vendor_gstin="06AAACA1234A1Z5",
        vendor_phone="+91 98110 23456",
        vendor_email="billing@apextech.in",
        customer_name="Hisab Enterprise Store",
        customer_address="Connaught Place, New Delhi - 110001",
        customer_gstin="07BBBCB5678B1Z2",
        subtotal=45000.00,
        discount_amount=0.00,
        taxable_amount=45000.00,
        cgst_amount=0.00,
        sgst_amount=0.00,
        igst_amount=8100.00,
        grand_total=53100.00,
        processing_status="COMPLETED",
        calculation_status="MATH_CONSISTENT",
        review_status="HUMAN_CONFIRMED",
        overall_confidence=0.96,
        is_demo=True,
        original_filename="Apex_Tech_Invoice_089.pdf",
        mime_type="application/pdf",
        page_count=1,
    )
    db.add(inv1)
    db.flush()

    item1 = InvoiceLineItem(
        invoice_id=inv1.id,
        item_name="Cloud Hosting Subscription - Enterprise (Annual)",
        hsn_code="998315",
        quantity=1,
        unit_price=35000.00,
        tax_rate=18,
        tax_amount=6300.00,
        line_total=35000.00,
    )
    item2 = InvoiceLineItem(
        invoice_id=inv1.id,
        item_name="Managed Security & SSL Add-on",
        hsn_code="998319",
        quantity=1,
        unit_price=10000.00,
        tax_rate=18,
        tax_amount=1800.00,
        line_total=10000.00,
    )
    tax1 = InvoiceTax(
        invoice_id=inv1.id,
        tax_type="IGST",
        rate=18,
        taxable_amount=45000.00,
        tax_amount=8100.00,
    )
    db.add_all([item1, item2, tax1])

    # 2. Math Discrepancy Invoice
    inv2 = Invoice(
        user_id=user_id,
        invoice_number="BLL-99214",
        invoice_date="2024-11-15",
        invoice_type="TAX_INVOICE",
        currency="INR",
        vendor_name="Metro Office Supplies & Stationery",
        vendor_address="14 Nehru Place, New Delhi - 110019",
        vendor_gstin="07AABCM4321C1Z8",
        vendor_phone="+91 11 4156 7890",
        customer_name="Hisab Enterprise Store",
        subtotal=12500.00,
        discount_amount=500.00,
        taxable_amount=12000.00,
        cgst_amount=1080.00,
        sgst_amount=980.00,
        igst_amount=0.00,
        grand_total=14060.00,
        processing_status="COMPLETED",
        calculation_status="MATH_DISCREPANCY",
        review_status="PENDING_REVIEW",
        overall_confidence=0.88,
        is_demo=True,
        original_filename="Stationery_Scan_Nov.jpg",
        mime_type="image/jpeg",
        page_count=1,
    )
    db.add(inv2)
    db.flush()

    issue2 = InvoiceValidationIssue(
        invoice_id=inv2.id,
        severity="ERROR",
        issue_type="GST_INCONSISTENCY",
        field_name="sgst_amount",
        message="Intra-state supply CGST (₹1,080.00) does not match SGST (₹980.00).",
        extracted_value="₹980.00",
        expected_value="₹1,080.00",
    )
    db.add(issue2)

    db.commit()
    return 2

def clear_demo_invoices(db: Session, user_id: str):
    """Deletes all demo invoices for this user without affecting real invoices."""
    demo_invoices = db.query(Invoice).filter(Invoice.user_id == user_id, Invoice.is_demo == True).all()
    count = len(demo_invoices)
    for inv in demo_invoices:
        db.delete(inv)
    db.commit()
    return count

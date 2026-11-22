import pytest
from app.services.verification import verification_engine

def test_math_consistent_invoice():
    data = {
        "invoice_number": "INV-1001",
        "invoice_date": "2024-11-20",
        "vendor_name": "Acme Tools",
        "subtotal": 1000.0,
        "discount_amount": 0.0,
        "taxable_amount": 1000.0,
        "cgst_amount": 90.0,
        "sgst_amount": 90.0,
        "igst_amount": 0.0,
        "grand_total": 1180.0,
        "line_items": [
            {
                "item_name": "Widget A",
                "quantity": 10,
                "unit_price": 100,
                "discount": 0,
                "line_total": 1000,
            }
        ],
    }
    result = verification_engine.verify_invoice(data)
    assert result["calculation_status"] == "MATH_CONSISTENT"
    assert len(result["issues"]) == 0

def test_math_discrepancy_cgst_sgst_mismatch():
    data = {
        "invoice_number": "INV-1002",
        "invoice_date": "2024-11-20",
        "vendor_name": "Office Mart",
        "subtotal": 1000.0,
        "discount_amount": 0.0,
        "taxable_amount": 1000.0,
        "cgst_amount": 90.0,
        "sgst_amount": 80.0,  # mismatch!
        "grand_total": 1170.0,
        "line_items": [
            {
                "item_name": "Office Paper",
                "quantity": 1,
                "unit_price": 1000,
                "discount": 0,
                "line_total": 1000,
            }
        ],
    }
    result = verification_engine.verify_invoice(data)
    assert result["calculation_status"] == "MATH_DISCREPANCY"
    assert any(i["issue_type"] == "GST_INCONSISTENCY" for i in result["issues"])

def test_math_discrepancy_item_total():
    data = {
        "invoice_number": "INV-1003",
        "invoice_date": "2024-11-20",
        "vendor_name": "Gadgets Inc",
        "subtotal": 500.0,
        "discount_amount": 0.0,
        "taxable_amount": 500.0,
        "cgst_amount": 0.0,
        "sgst_amount": 0.0,
        "igst_amount": 0.0,
        "grand_total": 500.0,
        "line_items": [
            {
                "item_name": "Faulty Item",
                "quantity": 2,
                "unit_price": 100,
                "discount": 0,
                "line_total": 300,  # 2 * 100 is 200, not 300!
            }
        ],
    }
    result = verification_engine.verify_invoice(data)
    assert result["calculation_status"] == "MATH_DISCREPANCY"
    assert any(i["issue_type"] == "CALCULATION_MISMATCH" for i in result["issues"])

def test_incomplete_data():
    data = {
        "invoice_number": None,  # Missing
        "invoice_date": None,
        "vendor_name": None,
        "subtotal": 100.0,
        "grand_total": 100.0,
        "line_items": [],
    }
    result = verification_engine.verify_invoice(data)
    assert result["calculation_status"] == "INCOMPLETE_DATA"
    assert any(i["issue_type"] == "MISSING_FIELD" for i in result["issues"])

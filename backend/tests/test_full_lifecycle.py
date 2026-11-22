import io
import fitz
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_complete_invoice_lifecycle_end_to_end():
    # 1. Register a fresh new user
    email = f"lifecycle_{id(client)}@example.com"
    reg_res = client.post("/api/auth/register", json={
        "email": email,
        "password": "LifecyclePassword2024!",
        "full_name": "Full Lifecycle User",
        "business_name": "Sunrise Hardware Ltd",
    })
    assert reg_res.status_code == 200
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Verify account is completely empty
    empty_list = client.get("/api/invoices", headers=headers)
    assert empty_list.status_code == 200
    assert len(empty_list.json()) == 0

    stats = client.get("/api/analytics/stats", headers=headers)
    assert stats.status_code == 200
    assert stats.json()["total_invoices"] == 0
    assert stats.json()["total_expenditure"] == 0

    # 3. Create and upload an invoice PDF
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "TAX INVOICE", fontsize=16)
    page.insert_text((50, 80), "Zenith Electricals Pvt Ltd", fontsize=12)
    page.insert_text((50, 100), "GSTIN: 07ABCDE1234F1Z5", fontsize=10)
    page.insert_text((50, 120), "Invoice No: INV-ZENITH-882", fontsize=10)
    page.insert_text((50, 140), "Invoice Date: 2024-11-21", fontsize=10)
    page.insert_text((50, 180), "Description Qty Rate Amount", fontsize=10)
    page.insert_text((50, 200), "LED Panel Lights 20 250 5000.00", fontsize=10)
    page.insert_text((50, 240), "Subtotal: 5000.00", fontsize=10)
    page.insert_text((50, 260), "CGST: 450.00", fontsize=10)
    page.insert_text((50, 280), "SGST: 450.00", fontsize=10)
    page.insert_text((50, 310), "Grand Total: 5900.00", fontsize=12)
    pdf_bytes = doc.tobytes()
    doc.close()

    upload_res = client.post("/api/invoices/upload", headers=headers, files={
        "file": ("zenith_invoice.pdf", io.BytesIO(pdf_bytes), "application/pdf")
    })
    assert upload_res.status_code == 200
    inv = upload_res.json()
    assert inv["invoice_number"] == "INV-ZENITH-882"
    assert inv["vendor_name"] == "Zenith Electricals Pvt Ltd"
    assert float(inv["grand_total"]) == 5900.0
    assert inv["is_duplicate"] is False
    assert inv["has_user_corrections"] is False
    inv_id = inv["id"]

    # 4. Multi-Signal Duplicate Check: Re-uploading document
    dup_res = client.post("/api/invoices/upload", headers=headers, files={
        "file": ("zenith_invoice_duplicate.pdf", io.BytesIO(pdf_bytes), "application/pdf")
    })
    assert dup_res.status_code == 200
    dup_inv = dup_res.json()
    assert dup_inv["is_duplicate"] is True
    assert dup_inv["duplicate_of_id"] == inv_id

    # 5. User Manual Correction & Audit History Logging
    update_res = client.put(f"/api/invoices/{inv_id}", headers=headers, json={
        "grand_total": 6000.0,
        "vendor_name": "Zenith Electricals & Lighting Ltd",
    })
    assert update_res.status_code == 200
    updated_inv = update_res.json()
    assert updated_inv["has_user_corrections"] is True
    assert float(updated_inv["grand_total"]) == 6000.0
    assert len(updated_inv["correction_history"]) >= 2

    # 6. Recalculate Endpoint check (verifies arithmetic discrepancy without mutating)
    recalc_res = client.post(f"/api/invoices/{inv_id}/recalculate", headers=headers)
    assert recalc_res.status_code == 200
    recalc_data = recalc_res.json()
    assert recalc_data["has_discrepancy"] is True
    assert len(recalc_data["suggestions"]) >= 1
    assert recalc_data["suggestions"][0]["suggested_value"] == 5900.0

    # 7. Guard User Corrections against accidental OCR reprocess overwrite
    reproc_conflict = client.post(f"/api/invoices/{inv_id}/reprocess", headers=headers, json={"force_overwrite_corrections": False})
    assert reproc_conflict.status_code == 409
    assert "manual user corrections" in reproc_conflict.json()["detail"]

    # 8. Human Review Confirmation
    confirm_res = client.post(f"/api/invoices/{inv_id}/confirm-review", headers=headers)
    assert confirm_res.status_code == 200
    assert confirm_res.json()["review_status"] == "HUMAN_CONFIRMED"

    # 9. Reports & Exports
    summary_res = client.get("/api/reports/summary", headers=headers)
    assert summary_res.status_code == 200
    assert summary_res.json()["total_invoices"] == 2

    csv_export = client.get("/api/reports/export?format=csv&report_type=ALL_INVOICES", headers=headers)
    assert csv_export.status_code == 200
    assert "INV-ZENITH-882" in csv_export.content.decode("utf-8")

    xlsx_export = client.get("/api/reports/export?format=xlsx&report_type=ALL_INVOICES", headers=headers)
    assert xlsx_export.status_code == 200
    assert len(xlsx_export.content) > 1000

    # 10. Deletion
    del_res = client.delete(f"/api/invoices/{inv_id}", headers=headers)
    assert del_res.status_code == 200
    assert client.get(f"/api/invoices/{inv_id}", headers=headers).status_code == 404

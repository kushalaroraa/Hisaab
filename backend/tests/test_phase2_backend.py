import io
import fitz
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def create_authenticated_user(prefix: str):
    email = f"{prefix}_{id(client)}@example.com"
    reg_res = client.post("/api/auth/register", json={
        "email": email,
        "password": "SecurePassword123!",
        "full_name": f"{prefix.capitalize()} User",
        "business_name": "Test Firm",
    })
    assert reg_res.status_code == 200
    token = reg_res.json()["access_token"]
    return email, {"Authorization": f"Bearer {token}"}

def generate_invoice_pdf(inv_num: str, vendor: str, date: str, total: float):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "TAX INVOICE", fontsize=16)
    page.insert_text((50, 80), vendor, fontsize=12)
    page.insert_text((50, 100), "GSTIN: 07AABCS1234A1Z5", fontsize=10)
    page.insert_text((50, 120), f"Invoice No: {inv_num}", fontsize=10)
    page.insert_text((50, 140), f"Invoice Date: {date}", fontsize=10)
    page.insert_text((50, 180), "Item Qty Rate Amount", fontsize=10)
    page.insert_text((50, 200), f"Service Item 1 {total} {total}", fontsize=10)
    page.insert_text((50, 240), f"Subtotal: {total}", fontsize=10)
    page.insert_text((50, 280), f"Grand Total: {total}", fontsize=12)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes

def test_new_user_starts_empty():
    _, headers = create_authenticated_user("empty_user")
    res = client.get("/api/invoices", headers=headers)
    assert res.status_code == 200
    assert len(res.json()) == 0

    stats_res = client.get("/api/analytics/stats", headers=headers)
    assert stats_res.status_code == 200
    assert stats_res.json()["total_invoices"] == 0
    assert stats_res.json()["total_expenditure"] == 0

def test_multi_signal_duplicate_detection():
    _, headers = create_authenticated_user("dup_user")

    # Upload first invoice
    pdf1 = generate_invoice_pdf("INV-DUP-101", "Vertex Cloud Solutions", "2024-11-18", 5000.0)
    files1 = {"file": ("invoice1.pdf", io.BytesIO(pdf1), "application/pdf")}
    res1 = client.post("/api/invoices/upload", headers=headers, files=files1)
    assert res1.status_code == 200
    inv1 = res1.json()
    assert inv1["is_duplicate"] is False

    # Upload exact same file -> Duplicate by hash
    files1_again = {"file": ("invoice1_copy.pdf", io.BytesIO(pdf1), "application/pdf")}
    res2 = client.post("/api/invoices/upload", headers=headers, files=files1_again)
    assert res2.status_code == 200
    inv2 = res2.json()
    assert inv2["is_duplicate"] is True
    assert inv2["duplicate_of_id"] == inv1["id"]
    assert "duplicate file hash" in inv2["duplicate_reason"].lower()

def test_user_corrections_and_audit_history():
    _, headers = create_authenticated_user("audit_user")

    pdf = generate_invoice_pdf("INV-AUDIT-001", "Delta Hardware Store", "2024-11-19", 2500.0)
    files = {"file": ("inv.pdf", io.BytesIO(pdf), "application/pdf")}
    res = client.post("/api/invoices/upload", headers=headers, files=files)
    inv = res.json()
    inv_id = inv["id"]
    assert inv["has_user_corrections"] is False

    # Update fields manually
    update_res = client.put(f"/api/invoices/{inv_id}", headers=headers, json={
        "vendor_name": "Delta Hardware Enterprises",
        "grand_total": 2750.0,
    })
    assert update_res.status_code == 200
    updated_inv = update_res.json()
    assert updated_inv["has_user_corrections"] is True
    assert len(updated_inv["correction_history"]) >= 1

    # Reprocess should conflict without force_overwrite_corrections
    reproc_res = client.post(f"/api/invoices/{inv_id}/reprocess", headers=headers, json={"force_overwrite_corrections": False})
    assert reproc_res.status_code == 409

    # Reprocess succeeds with force_overwrite_corrections
    reproc_force = client.post(f"/api/invoices/{inv_id}/reprocess", headers=headers, json={"force_overwrite_corrections": True})
    assert reproc_force.status_code == 200

def test_recalculate_endpoints():
    _, headers = create_authenticated_user("recalc_user")

    # Recalculate preview (stateless) with a discrepancy
    preview_res = client.post("/api/invoices/recalculate-preview", json={
        "subtotal": 1000.0,
        "cgst_amount": 90.0,
        "sgst_amount": 90.0,
        "grand_total": 1500.0,  # Intentional discrepancy: 1000 + 90 + 90 = 1180 != 1500
    })
    assert preview_res.status_code == 200
    preview_data = preview_res.json()
    assert preview_data["has_discrepancy"] is True
    assert preview_data["calculation_status"] == "MATH_DISCREPANCY"
    assert len(preview_data["suggestions"]) >= 1
    assert preview_data["suggestions"][0]["field_name"] == "grand_total"
    assert preview_data["suggestions"][0]["suggested_value"] == 1180.0

def test_reports_and_export():
    _, headers = create_authenticated_user("report_user")

    # Upload an invoice
    pdf = generate_invoice_pdf("INV-REP-77", "Global Logistics India", "2024-11-20", 8200.0)
    client.post("/api/invoices/upload", headers=headers, files={"file": ("logistics.pdf", io.BytesIO(pdf), "application/pdf")})

    # Summary
    summary_res = client.get("/api/reports/summary", headers=headers)
    assert summary_res.status_code == 200
    summary = summary_res.json()
    assert summary["total_invoices"] >= 1
    assert summary["total_spend"] >= 8200.0

    # CSV Export
    csv_res = client.get("/api/reports/export?format=csv&report_type=ALL_INVOICES", headers=headers)
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "Global Logistics India" in csv_res.content.decode("utf-8")

    # Excel (.xlsx) Export
    xlsx_res = client.get("/api/reports/export?format=xlsx&report_type=ALL_INVOICES", headers=headers)
    assert xlsx_res.status_code == 200
    assert "spreadsheetml" in xlsx_res.headers["content-type"]
    assert len(xlsx_res.content) > 500  # valid binary xlsx file

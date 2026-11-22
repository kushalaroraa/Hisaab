import io
import fitz
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_api_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "online"

def test_auth_workflow():
    # Register a new user
    email = f"test_{id(client)}@example.com"
    reg_res = client.post("/api/auth/register", json={
        "email": email,
        "password": "Password123!",
        "full_name": "Test User",
        "business_name": "Test Store",
    })
    assert reg_res.status_code == 200
    data = reg_res.json()
    assert "access_token" in data
    token = data["access_token"]

    # Verify /me endpoint
    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == email

    # Login
    login_res = client.post("/api/auth/login", json={
        "email": email,
        "password": "Password123!",
    })
    assert login_res.status_code == 200
    assert "access_token" in login_res.json()

def test_auth_route_redirect_fallback():
    """Verify requests to /auth/login without /api prefix receive HTTP 307 redirect."""
    res = client.post(
        "/auth/login",
        json={"email": "redirect_test@example.com", "password": "pass"},
        follow_redirects=False,
    )
    assert res.status_code == 307
    assert res.headers["location"] == "/api/auth/login"

def test_invoice_upload_and_verification():
    # Create test user
    email = f"uploader_{id(client)}@example.com"
    reg_res = client.post("/api/auth/register", json={
        "email": email,
        "password": "Password123!",
        "full_name": "Uploader User",
    })
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Generate a real in-memory test PDF with PyMuPDF
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "TAX INVOICE", fontsize=16)
    page.insert_text((50, 80), "Acme Industrial Supplies Pvt Ltd", fontsize=12)
    page.insert_text((50, 100), "GSTIN: 07AAAAA0000A1Z5", fontsize=10)
    page.insert_text((50, 120), "Invoice No: INV-TEST-9901", fontsize=10)
    page.insert_text((50, 140), "Invoice Date: 2024-11-20", fontsize=10)
    page.insert_text((50, 180), "Description Qty Rate Amount", fontsize=10)
    page.insert_text((50, 200), "Steel Bolts 10 100 1000.00", fontsize=10)
    page.insert_text((50, 240), "Subtotal: 1000.00", fontsize=10)
    page.insert_text((50, 260), "CGST: 90.00", fontsize=10)
    page.insert_text((50, 280), "SGST: 90.00", fontsize=10)
    page.insert_text((50, 310), "Grand Total: 1180.00", fontsize=12)

    pdf_bytes = doc.tobytes()
    doc.close()

    # Upload PDF
    files = {"file": ("test_invoice.pdf", io.BytesIO(pdf_bytes), "application/pdf")}
    upload_res = client.post("/api/invoices/upload", headers=headers, files=files)
    assert upload_res.status_code == 200
    inv = upload_res.json()
    assert inv["invoice_number"] == "INV-TEST-9901"
    assert inv["calculation_status"] in ["MATH_CONSISTENT", "INCOMPLETE_DATA", "MATH_DISCREPANCY"]
    invoice_id = inv["id"]

    # List invoices
    list_res = client.get("/api/invoices", headers=headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1

    # Confirm human review
    confirm_res = client.post(f"/api/invoices/{invoice_id}/confirm-review", headers=headers)
    assert confirm_res.status_code == 200
    assert confirm_res.json()["review_status"] == "HUMAN_CONFIRMED"

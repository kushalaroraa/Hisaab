import io
import uuid
import numpy as np
import cv2
import fitz
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def create_authenticated_user(email_prefix: str = "audit_user"):
    unique_id = uuid.uuid4().hex[:8]
    email = f"{email_prefix}_{unique_id}@example.com"
    password = "SecurePassword123!"
    reg_res = client.post("/api/auth/register", json={
        "email": email,
        "password": password,
        "full_name": "Audit Tester",
        "business_name": "Audit Corp",
    })
    assert reg_res.status_code == 200
    token = reg_res.json()["access_token"]
    return email, password, token, {"Authorization": f"Bearer {token}"}

# ============================================================================
# AUDIT FIX 1: PNG / IMAGE & SCANNED DOCUMENT UPLOAD TESTS
# ============================================================================

def test_png_standard_upload():
    """Verify standard 3-channel PNG upload succeeds without boundary errors."""
    _, _, _, headers = create_authenticated_user("png_std")
    
    # Generate 3-channel BGR image
    img = np.full((300, 400, 3), 245, dtype=np.uint8)
    # Add simple text
    cv2.putText(img, "Tax Invoice 9921", (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2)
    _, encoded = cv2.imencode(".png", img)
    
    files = {"file": ("invoice_sample.png", encoded.tobytes(), "image/png")}
    response = client.post("/api/invoices/upload", files=files, headers=headers)
    assert response.status_code == 200, f"Failed: {response.text}"
    data = response.json()
    assert data["processing_status"] == "COMPLETED"
    assert data["original_filename"] == "invoice_sample.png"
    assert "id" in data

def test_png_transparent_rgba_upload():
    """Verify 4-channel BGRA (transparent) PNG is composited on white background and succeeds."""
    _, _, _, headers = create_authenticated_user("png_rgba")
    
    # Generate 4-channel BGRA image with transparent background (alpha=0)
    img_rgba = np.zeros((300, 400, 4), dtype=np.uint8)
    # Draw dark text with full opacity (alpha=255)
    cv2.putText(img_rgba, "Invoice INV-001", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (20, 20, 20, 255), 2)
    _, encoded = cv2.imencode(".png", img_rgba)
    
    files = {"file": ("transparent_invoice.png", encoded.tobytes(), "image/png")}
    response = client.post("/api/invoices/upload", files=files, headers=headers)
    assert response.status_code == 200, f"Failed: {response.text}"
    data = response.json()
    assert data["processing_status"] == "COMPLETED"

def test_png_grayscale_upload():
    """Verify 1-channel Grayscale PNG bypasses cvtColor and does not crash OpenCV."""
    _, _, _, headers = create_authenticated_user("png_gray")
    
    # Generate 1-channel grayscale image (shape: H x W)
    img_gray = np.full((300, 400), 230, dtype=np.uint8)
    cv2.putText(img_gray, "Retail Bill 4410", (20, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, 0, 2)
    _, encoded = cv2.imencode(".png", img_gray)
    
    files = {"file": ("grayscale_invoice.png", encoded.tobytes(), "image/png")}
    response = client.post("/api/invoices/upload", files=files, headers=headers)
    assert response.status_code == 200, f"Failed: {response.text}"
    data = response.json()
    assert data["processing_status"] == "COMPLETED"

def test_jpg_upload():
    """Verify JPG/JPEG format upload succeeds."""
    _, _, _, headers = create_authenticated_user("jpg_user")
    
    img = np.full((300, 400, 3), 255, dtype=np.uint8)
    cv2.putText(img, "Store Receipt", (30, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2)
    _, encoded = cv2.imencode(".jpg", img)
    
    files = {"file": ("receipt.jpg", encoded.tobytes(), "image/jpeg")}
    response = client.post("/api/invoices/upload", files=files, headers=headers)
    assert response.status_code == 200
    assert response.json()["processing_status"] == "COMPLETED"

def test_scanned_pdf_upload():
    """Verify PDF containing raster images (scanned document) uploads and processes cleanly."""
    _, _, _, headers = create_authenticated_user("scanned_pdf")
    
    # Create in-memory PDF with raster image inserted
    doc = fitz.open()
    page = doc.new_page(width=400, height=500)
    img_np = np.full((200, 300, 3), 240, dtype=np.uint8)
    cv2.putText(img_np, "Scanned Paper Bill", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
    _, enc = cv2.imencode(".png", img_np)
    page.insert_image(fitz.Rect(50, 50, 350, 250), stream=enc.tobytes())
    pdf_bytes = doc.tobytes()
    doc.close()
    
    files = {"file": ("scanned_invoice.pdf", pdf_bytes, "application/pdf")}
    response = client.post("/api/invoices/upload", files=files, headers=headers)
    assert response.status_code == 200
    assert response.json()["processing_status"] == "COMPLETED"

def test_corrupted_image_rejected():
    """Verify corrupted image returns 400 Bad Request, not unhandled 500."""
    _, _, _, headers = create_authenticated_user("corrupt_img")
    
    corrupted_bytes = b"NOT_A_VALID_PNG_FILE_HEADER_1234567890"
    files = {"file": ("corrupted.png", corrupted_bytes, "image/png")}
    response = client.post("/api/invoices/upload", files=files, headers=headers)
    assert response.status_code == 400
    assert "corrupted or unreadable" in response.json()["detail"].lower()

def test_corrupted_pdf_rejected():
    """Verify corrupted PDF returns 400 Bad Request, not unhandled 500."""
    _, _, _, headers = create_authenticated_user("corrupt_pdf")
    
    corrupted_bytes = b"%PDF-1.4 but completely truncated and broken content..."
    files = {"file": ("corrupted.pdf", corrupted_bytes, "application/pdf")}
    response = client.post("/api/invoices/upload", files=files, headers=headers)
    assert response.status_code == 400
    assert "corrupted" in response.json()["detail"].lower()

def test_empty_file_rejected():
    """Verify 0-byte file returns 400 Bad Request."""
    _, _, _, headers = create_authenticated_user("empty_file")
    
    files = {"file": ("empty.png", b"", "image/png")}
    response = client.post("/api/invoices/upload", files=files, headers=headers)
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()

def test_unsupported_file_rejected():
    """Verify unsupported file extension returns 400 Bad Request."""
    _, _, _, headers = create_authenticated_user("unsupported")
    
    files = {"file": ("document.txt", b"Hello world text file", "text/plain")}
    response = client.post("/api/invoices/upload", files=files, headers=headers)
    assert response.status_code == 400
    assert "unsupported" in response.json()["detail"].lower()

# ============================================================================
# AUDIT FIX 2: REGISTRATION & MOBILE AUTHENTICATION TESTS
# ============================================================================

def test_registration_success_and_login():
    """Verify normal registration with trimming and subsequent login."""
    unique = uuid.uuid4().hex[:6]
    email = f"MobileUser_{unique}@Company.Com"
    
    # Register with mixed casing and spaces
    reg_res = client.post("/api/auth/register", json={
        "email": f"  {email}  ",
        "password": "ValidPassword123!",
        "full_name": "  Mobile User  ",
        "business_name": "  Mobile Corp  ",
    })
    assert reg_res.status_code == 200, f"Registration failed: {reg_res.text}"
    data = reg_res.json()
    assert "access_token" in data
    # Stored email must be clean lowercase
    assert data["user"]["email"] == email.strip().lower()
    assert data["user"]["full_name"] == "Mobile User"
    assert data["user"]["business_name"] == "Mobile Corp"
    
    # Login using different casing
    login_res = client.post("/api/auth/login", json={
        "email": f"MOBILEUSER_{unique}@company.COM",
        "password": "ValidPassword123!",
    })
    assert login_res.status_code == 200
    assert "access_token" in login_res.json()

def test_registration_duplicate_email_returns_400_not_500():
    """Verify duplicate registration returns 400 Bad Request (NOT 500)."""
    unique = uuid.uuid4().hex[:6]
    base_email = f"dupcheck_{unique}@domain.com"
    
    # First registration
    r1 = client.post("/api/auth/register", json={
        "email": base_email,
        "password": "Password123!",
        "full_name": "First User",
    })
    assert r1.status_code == 200
    
    # Second registration with uppercase and extra spaces
    r2 = client.post("/api/auth/register", json={
        "email": f"  {base_email.upper()}  ",
        "password": "Password123!",
        "full_name": "Second User",
    })
    assert r2.status_code == 400, f"Expected 400 Bad Request, got {r2.status_code}: {r2.text}"
    assert "already exists" in r2.json()["detail"].lower()

def test_registration_short_password_rejected():
    """Verify short password (< 6 chars) returns 400/422 validation error, NOT 500."""
    response = client.post("/api/auth/register", json={
        "email": "shortpass@example.com",
        "password": "123",
        "full_name": "Short Pass User",
    })
    assert response.status_code in [400, 422]
    # Ensure error is informative
    err_text = response.text.lower()
    assert "6 characters" in err_text or "password" in err_text

def test_registration_invalid_email_rejected():
    """Verify malformed email returns 400/422, NOT 500."""
    response = client.post("/api/auth/register", json={
        "email": "notanemailaddress",
        "password": "Password123!",
        "full_name": "Invalid Email User",
    })
    assert response.status_code in [400, 422]
    assert "email" in response.text.lower()

def test_registration_blank_name_rejected():
    """Verify whitespace-only full_name returns 400/422, NOT 500."""
    response = client.post("/api/auth/register", json={
        "email": "blankname@example.com",
        "password": "Password123!",
        "full_name": "   ",
    })
    assert response.status_code in [400, 422]

# ============================================================================
# AUDIT FIX 3: RASTER IMAGE OCR & FIELD PARSING ACCURACY TESTS
# ============================================================================

def test_invoice1_png_extraction_accuracy():
    """Verify invoice1.png extracts number, date, vendor, line items, and total."""
    _, _, _, headers = create_authenticated_user("inv1_user")
    
    # Read invoice1.png from test fixtures
    with open("backend/tests/fixtures/invoice1.png", "rb") as f:
        img_bytes = f.read()

    files = {"file": ("invoice1.png", img_bytes, "image/png")}
    response = client.post("/api/invoices/upload", files=files, headers=headers)
    assert response.status_code == 200, f"Upload failed: {response.text}"
    data = response.json()

    assert data["invoice_number"] == "0000354"
    assert data["invoice_date"] == "01/01/2019"
    assert data["due_date"] == "02/01/2019"
    assert "SCP Service" in data["vendor_name"]
    assert data["currency"] == "USD"
    assert data["grand_total"] == 900.0
    assert data["subtotal"] == 900.0
    assert len(data["line_items"]) == 3

    # Check line items
    items_by_name = {it["item_name"]: it for it in data["line_items"]}
    assert "Item 1" in items_by_name
    assert items_by_name["Item 1"]["unit_price"] == 100.0
    assert items_by_name["Item 1"]["quantity"] == 1.0
    assert items_by_name["Item 1"]["line_total"] == 100.0

    assert "Item 2" in items_by_name
    assert items_by_name["Item 2"]["unit_price"] == 300.0
    assert items_by_name["Item 2"]["quantity"] == 1.0
    assert items_by_name["Item 2"]["line_total"] == 300.0

    assert "Item 3" in items_by_name
    assert items_by_name["Item 3"]["unit_price"] == 500.0
    assert items_by_name["Item 3"]["quantity"] == 1.0
    assert items_by_name["Item 3"]["line_total"] == 500.0

def test_alternative_gst_layout_extraction_accuracy():
    """Verify raster invoice with alternative layout (Indian GST) extracts all fields accurately."""
    _, _, _, headers = create_authenticated_user("gst_user")

    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    page.insert_text((50, 50), "TAX INVOICE", fontsize=18)
    page.insert_text((50, 80), "Acme Industrial Supplies Pvt Ltd", fontsize=14)
    page.insert_text((50, 105), "GSTIN: 07AAAAA0000A1Z5", fontsize=10)
    page.insert_text((350, 80), "Invoice No: INV-2024-889", fontsize=11)
    page.insert_text((350, 105), "Date: 15/10/2024", fontsize=10)
    page.insert_text((350, 125), "Due Date: 30/10/2024", fontsize=10)
    page.insert_text((50, 180), "Item Description         Qty    Unit Price    Total Amount", fontsize=10)
    page.insert_text((50, 210), "Heavy Duty Electric Motor  2     4500.00       9000.00", fontsize=10)
    page.insert_text((50, 235), "Precision Ball Bearings    5      200.00       1000.00", fontsize=10)
    page.insert_text((350, 300), "Sub Total: 10000.00", fontsize=11)
    page.insert_text((350, 325), "CGST: 900.00", fontsize=10)
    page.insert_text((350, 345), "SGST: 900.00", fontsize=10)
    page.insert_text((350, 375), "Grand Total: 11800.00", fontsize=13)

    pix = page.get_pixmap(dpi=150)
    png_bytes = pix.tobytes("png")
    doc.close()

    files = {"file": ("gst_tax_invoice.png", png_bytes, "image/png")}
    response = client.post("/api/invoices/upload", files=files, headers=headers)
    assert response.status_code == 200, f"Upload failed: {response.text}"
    data = response.json()

    assert data["invoice_number"] == "INV-2024-889"
    assert data["invoice_date"] == "15/10/2024"
    assert data["due_date"] == "30/10/2024"
    assert "Acme Industrial Supplies" in data["vendor_name"]
    assert data["vendor_gstin"] == "07AAAAA0000A1Z5"
    assert data["currency"] == "INR"
    assert data["subtotal"] == 10000.0
    assert data["cgst_amount"] == 900.0
    assert data["sgst_amount"] == 900.0
    assert data["grand_total"] == 11800.0
    assert len(data["line_items"]) == 2


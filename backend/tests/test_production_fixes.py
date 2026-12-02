import io
import json
import os
import uuid
from unittest.mock import MagicMock, patch

import fitz
import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app
from app.services.storage import StorageUnavailableError
from app.services.verification import verification_engine

client = TestClient(app)

MAGGI_FIXTURE_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "fixtures", "maggi_hotspot_receipt.jpg"
)


def _create_user(prefix: str = "reg_user"):
    email = f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"
    res = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": "Regression Tester",
            "business_name": "Test Store",
        },
    )
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.json()["user"]


def _build_test_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "TAX INVOICE", fontsize=16)
    page.insert_text((50, 80), "Kisan Agro Traders Pvt Ltd", fontsize=12)
    page.insert_text((50, 100), "GSTIN: 07AABCK1234L1Z5", fontsize=10)
    page.insert_text((50, 120), "Invoice No: KISAN-2026-01", fontsize=10)
    page.insert_text((50, 140), "Invoice Date: 2026-12-01", fontsize=10)
    page.insert_text((50, 180), "Item Qty Rate Amount", fontsize=10)
    page.insert_text((50, 200), "Organic Rice 2 500 1000.00", fontsize=10)
    page.insert_text((50, 240), "Subtotal: 1000.00", fontsize=10)
    page.insert_text((50, 260), "CGST: 25.00", fontsize=10)
    page.insert_text((50, 280), "SGST: 25.00", fontsize=10)
    page.insert_text((50, 310), "Grand Total: 1050.00", fontsize=12)
    data = doc.tobytes()
    doc.close()
    return data


def test_maggi_receipt_ocr_extraction_and_rounding_regression():
    """
    Regression test using the actual Maggi Hotspot thermal receipt photo:
    - Patties Vegetable unit_price ~= 33.33 (not 133.33)
    - Cappuccino unit_price ~= 28.57
    - CGST = 1.50, SGST = 1.50, Grand Total = 65.00
    - Accounting for displayed POS rounding, calculation_status is MATH_CONSISTENT
      while review_status starts as PENDING_REVIEW.
    """
    assert os.path.exists(MAGGI_FIXTURE_PATH), "Maggi receipt fixture image missing"
    headers, _ = _create_user("maggi_ocr")

    with open(MAGGI_FIXTURE_PATH, "rb") as f:
        img_bytes = f.read()

    res = client.post(
        "/api/invoices/upload",
        headers=headers,
        files={"file": ("maggi_hotspot_receipt.jpg", img_bytes, "image/jpeg")},
    )
    assert res.status_code == 200, res.text
    inv = res.json()

    assert inv["review_status"] == "PENDING_REVIEW"
    assert inv["calculation_status"] == "MATH_CONSISTENT"
    assert abs(float(inv["cgst_amount"]) - 1.50) < 0.01
    assert abs(float(inv["sgst_amount"]) - 1.50) < 0.01
    assert abs(float(inv["grand_total"]) - 65.00) < 0.01
    assert len(inv["line_items"]) == 2

    patties = inv["line_items"][0]
    cappuccino = inv["line_items"][1]
    assert "patties" in patties["item_name"].lower()
    assert patties["quantity"] == 1.0
    assert abs(patties["unit_price"] - 33.33) < 0.05
    assert abs(patties["line_total"] - 33.30) < 0.05

    assert cappuccino["quantity"] == 1.0
    assert abs(cappuccino["unit_price"] - 28.57) < 0.05
    assert abs(cappuccino["line_total"] - 28.50) < 0.05

    # Ensure rounding notes are recorded as INFO without causing false discrepancy
    assert any(i["issue_type"] == "DISPLAY_ROUNDING" and i["severity"] == "INFO" for i in inv["validation_issues"])

    # Original image retrieval via View Original endpoint matches uploaded bytes exactly
    file_res = client.get(f"/api/invoices/{inv['id']}/file", headers=headers)
    assert file_res.status_code == 200
    assert file_res.content == img_bytes


def test_rounding_tolerances_do_not_hide_genuine_discrepancies():
    """Verify genuine billing errors (>0.10 per line or >0.50 grand total) still trigger MATH_DISCREPANCY."""
    bad_line = verification_engine.verify_invoice({
        "invoice_number": "ERR-1",
        "invoice_date": "2026-12-01",
        "vendor_name": "Test Cafe",
        "subtotal": 61.80,
        "cgst_amount": 1.50,
        "sgst_amount": 1.50,
        "grand_total": 65.00,
        "line_items": [
            {"item_name": "Patties", "quantity": 1, "unit_price": 133.33, "discount": 0, "line_total": 33.30},
            {"item_name": "Cappuccino", "quantity": 1, "unit_price": 28.57, "discount": 0, "line_total": 28.50},
        ],
    })
    assert bad_line["calculation_status"] == "MATH_DISCREPANCY"
    assert bad_line["has_discrepancy"] is True

    bad_total = verification_engine.verify_invoice({
        "invoice_number": "ERR-2",
        "invoice_date": "2026-12-01",
        "vendor_name": "Test Cafe",
        "subtotal": 100.00,
        "cgst_amount": 2.50,
        "sgst_amount": 2.50,
        "grand_total": 106.00,  # diff 1.00 > 0.50
        "line_items": [
            {"item_name": "Item", "quantity": 1, "unit_price": 100.00, "discount": 0, "line_total": 100.00},
        ],
    })
    assert bad_total["calculation_status"] == "MATH_DISCREPANCY"


def test_edit_persistence_confirm_review_and_independent_statuses():
    """
    Verifies:
    - Editing a wrong rate (133.33 -> 33.33) persists to DB and recalculates totals.
    - Correction history & raw_extracted_data are preserved.
    - Confirm as Verified can save pending edits first and sets HUMAN_CONFIRMED.
    - Confirming an invoice with a genuine discrepancy preserves MATH_DISCREPANCY + HUMAN_CONFIRMED.
    - Dashboard stats & Reports summary update immediately after edits and deletion.
    """
    headers, _ = _create_user("edit_persist")
    pdf_bytes = _build_test_pdf()

    upload_res = client.post(
        "/api/invoices/upload",
        headers=headers,
        files={"file": ("kisan_invoice.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert upload_res.status_code == 200
    inv = upload_res.json()
    inv_id = inv["id"]
    assert inv["review_status"] == "PENDING_REVIEW"
    assert inv["calculation_status"] == "MATH_CONSISTENT"

    # Introduce an erroneous rate (133.33) -> triggers MATH_DISCREPANCY while remaining PENDING_REVIEW
    err_res = client.put(
        f"/api/invoices/{inv_id}",
        headers=headers,
        json={
            "subtotal": 61.80,
            "taxable_amount": 61.80,
            "cgst_amount": 1.50,
            "sgst_amount": 1.50,
            "grand_total": 65.00,
            "line_items": [
                {"item_name": "Patties Vegetable", "quantity": 1, "unit_price": 133.33, "line_total": 33.30},
                {"item_name": "Cappuccino", "quantity": 1, "unit_price": 28.57, "line_total": 28.50},
            ],
        },
    )
    assert err_res.status_code == 200
    err_inv = err_res.json()
    assert err_inv["calculation_status"] == "MATH_DISCREPANCY"
    assert err_inv["review_status"] == "PENDING_REVIEW"
    assert err_inv["line_items"][0]["unit_price"] == 133.33
    assert err_inv["has_user_corrections"] is True

    # Confirm as Verified WHILE passing the corrected rate (33.33) in the same action
    confirm_res = client.post(
        f"/api/invoices/{inv_id}/confirm-review",
        headers=headers,
        json={
            "subtotal": 61.80,
            "taxable_amount": 61.80,
            "cgst_amount": 1.50,
            "sgst_amount": 1.50,
            "grand_total": 65.00,
            "line_items": [
                {"item_name": "Patties Vegetable", "quantity": 1, "unit_price": 33.33, "line_total": 33.30},
                {"item_name": "Cappuccino", "quantity": 1, "unit_price": 28.57, "line_total": 28.50},
            ],
        },
    )
    assert confirm_res.status_code == 200
    confirmed = confirm_res.json()
    assert confirmed["review_status"] == "HUMAN_CONFIRMED"
    assert confirmed["calculation_status"] == "MATH_CONSISTENT"
    assert confirmed["line_items"][0]["unit_price"] == 33.33

    # Re-fetch from DB to verify persistence across reloads
    refetch = client.get(f"/api/invoices/{inv_id}", headers=headers).json()
    assert refetch["line_items"][0]["unit_price"] == 33.33
    assert refetch["review_status"] == "HUMAN_CONFIRMED"
    assert refetch["calculation_status"] == "MATH_CONSISTENT"
    assert refetch["raw_extracted_data"] is not None
    raw_ocr = json.loads(refetch["raw_extracted_data"])
    assert float(raw_ocr["grand_total"]) == 1050.0  # Original OCR preserved!
    assert len(refetch["correction_history"]) >= 1

    # Verify Analytics & Reports reflect the updated 65.00 amount and monthly spending
    stats = client.get("/api/analytics/stats", headers=headers).json()
    assert abs(stats["total_expenditure"] - 65.0) < 0.01
    assert stats["verified_count"] == 1
    assert stats["pending_review_count"] == 0

    summary = client.get("/api/reports/summary", headers=headers).json()
    assert abs(summary["total_spend"] - 65.0) < 0.01
    assert len(summary["monthly_spending"]) == 1
    assert abs(summary["monthly_spending"][0]["spend"] - 65.0) < 0.01

    # Now confirm a genuine discrepancy stays MATH_DISCREPANCY + HUMAN_CONFIRMED simultaneously
    discrep_confirm = client.post(
        f"/api/invoices/{inv_id}/confirm-review",
        headers=headers,
        json={"grand_total": 500.0},
    )
    assert discrep_confirm.status_code == 200
    dc = discrep_confirm.json()
    assert dc["calculation_status"] == "MATH_DISCREPANCY"
    assert dc["review_status"] == "HUMAN_CONFIRMED"

    # Reprocessing blocked without force_overwrite_corrections
    assert client.post(f"/api/invoices/{inv_id}/reprocess", headers=headers).status_code == 409

    # Delete invoice and verify removal from every panel & analytics
    del_res = client.delete(f"/api/invoices/{inv_id}", headers=headers)
    assert del_res.status_code == 200
    assert client.get(f"/api/invoices/{inv_id}", headers=headers).status_code == 404
    assert client.get(f"/api/invoices/{inv_id}/file", headers=headers).status_code == 404
    assert len(client.get("/api/invoices", headers=headers).json()) == 0
    assert client.get("/api/analytics/stats", headers=headers).json()["total_expenditure"] == 0
    assert client.get("/api/reports/summary", headers=headers).json()["total_spend"] == 0


def test_file_access_requires_authentication_and_ownership():
    """Verify unauthenticated requests and other users cannot read invoices or original files."""
    headers1, _ = _create_user("owner1")
    headers2, _ = _create_user("other2")
    pdf_bytes = _build_test_pdf()

    upload_res = client.post(
        "/api/invoices/upload",
        headers=headers1,
        files={"file": ("owner.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
    )
    assert upload_res.status_code == 200
    inv_id = upload_res.json()["id"]
    assert upload_res.json()["file_url"] == f"/api/invoices/{inv_id}/file"

    # Missing JWT -> 401 Unauthorized (never falls back to demo user)
    assert client.get("/api/invoices").status_code == 401
    assert client.get(f"/api/invoices/{inv_id}/file").status_code == 401

    # Different authenticated user -> 404 Not Found
    assert client.get(f"/api/invoices/{inv_id}/file", headers=headers2).status_code == 404

    # Owner gets exact PDF bytes
    owner_file = client.get(f"/api/invoices/{inv_id}/file", headers=headers1)
    assert owner_file.status_code == 200
    assert owner_file.content == pdf_bytes
    assert "application/pdf" in owner_file.headers["content-type"]


def test_cloudinary_upload_view_reprocess_and_safe_deletion():
    """
    Verifies Cloudinary storage lifecycle:
    - Upload stores PDFs as resource_type='raw' and images as resource_type='image'.
    - file_url streams retrieved bytes through authenticated /file endpoint.
    - Reprocess downloads from Cloudinary and re-runs OCR.
    - Transient Cloudinary delete failure rolls back DB delete (503) so state stays consistent.
    - Successful Cloudinary destroy removes asset and DB row cleanly.
    """
    headers, _ = _create_user("cloud_user")
    pdf_bytes = _build_test_pdf()

    with (
        patch.object(settings, "CLOUDINARY_CLOUD_NAME", "demo_cloud"),
        patch.object(settings, "CLOUDINARY_API_KEY", "demo_key"),
        patch.object(settings, "CLOUDINARY_API_SECRET", "demo_secret"),
        patch("app.services.storage.cloudinary.uploader.upload") as mock_upload,
        patch("app.services.storage.httpx.get") as mock_http_get,
        patch("app.services.storage.cloudinary.uploader.destroy") as mock_destroy,
    ):
        mock_upload.return_value = {
            "public_id": "hisaab/invoices/u1/abc.pdf",
            "secure_url": "https://res.cloudinary.com/demo_cloud/raw/upload/v1/hisaab/invoices/u1/abc.pdf",
            "resource_type": "raw",
        }
        mock_http_get.return_value = MagicMock(status_code=200, content=pdf_bytes)

        up_res = client.post(
            "/api/invoices/upload",
            headers=headers,
            files={"file": ("cloud_test.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        )
        assert up_res.status_code == 200, up_res.text
        inv = up_res.json()
        inv_id = inv["id"]
        assert inv["storage_provider"] == "cloudinary"
        assert inv["file_url"] == f"/api/invoices/{inv_id}/file"
        assert mock_upload.call_args.kwargs["resource_type"] == "raw"

        # View Original fetches from Cloudinary
        file_res = client.get(f"/api/invoices/{inv_id}/file", headers=headers)
        assert file_res.status_code == 200
        assert file_res.content == pdf_bytes

        # Reprocess fetches from Cloudinary
        rep_res = client.post(f"/api/invoices/{inv_id}/reprocess", headers=headers)
        assert rep_res.status_code == 200

        # Simulate transient Cloudinary error on delete -> must rollback DB delete & return 503
        mock_destroy.side_effect = RuntimeError("Cloudinary network timeout")
        fail_del = client.delete(f"/api/invoices/{inv_id}", headers=headers)
        assert fail_del.status_code == 503
        # Invoice must STILL exist in DB because delete rolled back!
        assert client.get(f"/api/invoices/{inv_id}", headers=headers).status_code == 200

        # Retry delete when Cloudinary recovers -> succeeds and destroys asset
        mock_destroy.side_effect = None
        mock_destroy.return_value = {"result": "ok"}
        ok_del = client.delete(f"/api/invoices/{inv_id}", headers=headers)
        assert ok_del.status_code == 200
        mock_destroy.assert_called_with(
            "hisaab/invoices/u1/abc.pdf", resource_type="raw", invalidate=True
        )
        assert client.get(f"/api/invoices/{inv_id}", headers=headers).status_code == 404


def test_production_requires_cloudinary_without_local_fallback():
    """Verify production/Render refuses local filesystem fallback when Cloudinary creds are missing."""
    headers, _ = _create_user("prod_guard")
    pdf_bytes = _build_test_pdf()

    with (
        patch.object(settings, "ENVIRONMENT", "production"),
        patch.object(settings, "CLOUDINARY_CLOUD_NAME", ""),
        patch.object(settings, "CLOUDINARY_API_KEY", ""),
        patch.object(settings, "CLOUDINARY_API_SECRET", ""),
    ):
        res = client.post(
            "/api/invoices/upload",
            headers=headers,
            files={"file": ("prod_test.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        )
        assert res.status_code == 503
        assert "cloudinary" in res.json()["detail"].lower()

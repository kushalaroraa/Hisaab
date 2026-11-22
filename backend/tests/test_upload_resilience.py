import io
import os
import uuid
import numpy as np
import cv2
import fitz
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app.core.config import settings
from app.services.ocr import ocr_pipeline

client = TestClient(app)

def get_auth_headers(prefix: str = "resilience_user"):
    uid = uuid.uuid4().hex[:6]
    email = f"{prefix}_{uid}@example.com"
    reg = client.post("/api/auth/register", json={
        "email": email,
        "password": "Password123!",
        "full_name": "Resilience User",
    })
    assert reg.status_code == 200
    token = reg.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

def test_image_downscaling_preserves_aspect_ratio_on_large_images(tmp_path):
    """Verify images > 2000px are downscaled preserving exact aspect ratio."""
    # Create large 3000x1500 image (2:1 aspect ratio)
    large_img = np.full((1500, 3000, 3), 250, dtype=np.uint8)
    test_path = str(tmp_path / "large_invoice.png")
    cv2.imwrite(test_path, large_img)

    processed = ocr_pipeline.preprocess_image(test_path)
    assert processed is not None
    h, w = processed.shape[:2]
    assert max(h, w) == 2000
    assert w == 2000
    assert h == 1000
    # Aspect ratio preserved (2.0)
    assert abs((w / h) - 2.0) < 0.01

def test_ocr_exception_returns_truthful_manual_review_error_state():
    """Verify that an OCR engine failure does not crash and truthfully returns manual-review state."""
    headers = get_auth_headers("ocr_fail")

    # Generate a small image
    img = np.full((300, 400, 3), 240, dtype=np.uint8)
    cv2.putText(img, "Tax Invoice Sample", (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
    _, encoded = cv2.imencode(".png", img)

    # Mock the OCR engine invocation to simulate an unexpected ONNX runtime failure
    with patch.object(ocr_pipeline, "_ocr_engine", create=True) as mock_engine:
        mock_engine.side_effect = RuntimeError("ONNX Runtime engine memory allocation failure")
        with patch.object(type(ocr_pipeline), "ocr_engine", property(lambda self: mock_engine)):
            files = {"file": ("failing_ocr_sample.png", encoded.tobytes(), "image/png")}
            res = client.post("/api/invoices/upload", headers=headers, files=files)

    assert res.status_code == 200
    data = res.json()
    # Confirms it is truthful and not falsely marked as successfully extracted
    assert data["overall_confidence"] == 0.0
    assert data["calculation_status"] == "INCOMPLETE_DATA"
    assert data["review_status"] == "PENDING_REVIEW"
    issue_types = [i["issue_type"] for i in data["validation_issues"]]
    assert "OCR_EXTRACTION_FAILED" in issue_types

def test_upload_cleanup_on_empty_or_corrupted_file():
    """Verify that failed/corrupt uploads do not leave orphaned files in uploads directory."""
    headers = get_auth_headers("cleanup_user")
    initial_files = set(os.listdir(settings.UPLOAD_DIR)) if os.path.exists(settings.UPLOAD_DIR) else set()

    # 1. Test empty file
    files = {"file": ("empty.png", b"", "image/png")}
    res = client.post("/api/invoices/upload", headers=headers, files=files)
    assert res.status_code == 400
    current_files = set(os.listdir(settings.UPLOAD_DIR))
    assert current_files == initial_files, "Empty file was not cleaned up from uploads directory"

    # 2. Test corrupted PDF
    files = {"file": ("corrupt.pdf", b"%PDF-1.4 corrupted incomplete stream", "application/pdf")}
    res = client.post("/api/invoices/upload", headers=headers, files=files)
    assert res.status_code == 400
    current_files = set(os.listdir(settings.UPLOAD_DIR))
    assert current_files == initial_files, "Corrupt PDF was not cleaned up from uploads directory"

def test_upload_database_error_cleans_up_file_and_rolls_back():
    """Verify that a database error cleans up the saved file and returns HTTP 500 without orphan."""
    headers = get_auth_headers("db_fail")
    initial_files = set(os.listdir(settings.UPLOAD_DIR)) if os.path.exists(settings.UPLOAD_DIR) else set()

    # Create valid PDF
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((50, 50), "TAX INVOICE 123", fontsize=14)
    pdf_bytes = doc.tobytes()
    doc.close()

    # Simulate database failure during commit
    with patch("sqlalchemy.orm.Session.commit", side_effect=Exception("Database connection terminated")):
        files = {"file": ("db_fail_test.pdf", pdf_bytes, "application/pdf")}
        res = client.post("/api/invoices/upload", headers=headers, files=files)

    assert res.status_code == 500
    assert "detail" in res.json()
    current_files = set(os.listdir(settings.UPLOAD_DIR))
    assert current_files == initial_files, "Saved file was not cleaned up after database failure"

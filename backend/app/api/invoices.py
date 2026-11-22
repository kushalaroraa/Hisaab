import os
import json
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc, asc

logger = logging.getLogger("hisab.invoices")
from app.api.deps import get_db, get_current_user
from app.models.user import User
from app.models.invoice import (
    Invoice,
    InvoiceLineItem,
    InvoiceTax,
    InvoiceValidationIssue,
    InvoiceCorrectionHistory,
)
from app.schemas.invoice import (
    InvoiceOut,
    InvoiceUpdate,
    RecalculateResponse,
    RecalculatePreviewRequest,
    ReprocessRequest,
)
from app.services.storage import storage_service
from app.services.ocr import ocr_pipeline
from app.services.verification import verification_engine
from app.services.duplicate_detector import duplicate_detector

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
}
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}

router = APIRouter(prefix="/invoices", tags=["Invoices"])

@router.post("/upload", response_model=InvoiceOut)
async def upload_invoice(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Ingests PDF or image invoice, runs OCR & text extraction,
    executes mathematical validation, checks multi-signal duplicates,
    and stores normalized invoice record with preserved raw OCR state.
    """
    ext = os.path.splitext(file.filename or "")[1].lower()
    content_type = (file.content_type or "").lower()

    if ext and ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{ext}'. Please upload a PDF, PNG, JPG, or WEBP document.",
        )
    if not ext and content_type and content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Please upload a PDF, PNG, JPG, or WEBP document.",
        )

    stored_path = None
    try:
        # 1. Save file to disk
        stored_path, original_filename, file_size, file_hash = await storage_service.save_upload_file(file)

        # Validate non-empty file
        if file_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded file is empty. Please upload a valid invoice document.",
            )

        # Validate file integrity and readability
        is_pdf = (ext == ".pdf") or (content_type == "application/pdf")
        if is_pdf:
            try:
                import fitz
                test_doc = fitz.open(stored_path)
                if len(test_doc) == 0:
                    test_doc.close()
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="The uploaded PDF document contains no pages.",
                    )
                test_doc.close()
            except HTTPException:
                raise
            except Exception:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="The uploaded PDF document is corrupted and cannot be read.",
                )
        else:
            img = ocr_pipeline.read_image_safely(stored_path)
            if img is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="The uploaded image file is corrupted or unreadable.",
                )

        # 2. Run OCR & Extraction Pipeline
        extracted_data = ocr_pipeline.extract_document(stored_path, file.content_type)

        # 3. Run Mathematical Verification Engine
        verification_results = verification_engine.verify_invoice(extracted_data)

        # 4. Multi-Signal Duplicate Detection
        is_dup, dup_id, dup_reason = duplicate_detector.check_duplicate(
            db=db,
            user_id=current_user.id,
            file_hash=file_hash,
            vendor_name=extracted_data.get("vendor_name"),
            vendor_gstin=extracted_data.get("vendor_gstin"),
            invoice_number=extracted_data.get("invoice_number"),
            invoice_date=extracted_data.get("invoice_date"),
            grand_total=extracted_data.get("grand_total"),
        )

        # Serialize raw extracted data to preserve original OCR values
        raw_json = json.dumps(extracted_data, default=str)

        # 5. Create Invoice Record
        invoice = Invoice(
            user_id=current_user.id,
            invoice_number=extracted_data.get("invoice_number"),
            invoice_date=extracted_data.get("invoice_date"),
            due_date=extracted_data.get("due_date"),
            currency=extracted_data.get("currency") or "INR",
            vendor_name=extracted_data.get("vendor_name"),
            vendor_address=extracted_data.get("vendor_address"),
            vendor_gstin=extracted_data.get("vendor_gstin"),
            vendor_phone=extracted_data.get("vendor_phone"),
            vendor_email=extracted_data.get("vendor_email"),
            customer_gstin=extracted_data.get("customer_gstin"),
            subtotal=extracted_data.get("subtotal") or 0.0,
            discount_amount=extracted_data.get("discount_amount") or 0.0,
            taxable_amount=extracted_data.get("taxable_amount") or 0.0,
            cgst_amount=extracted_data.get("cgst_amount") or 0.0,
            sgst_amount=extracted_data.get("sgst_amount") or 0.0,
            igst_amount=extracted_data.get("igst_amount") or 0.0,
            round_off=extracted_data.get("round_off") or 0.0,
            grand_total=extracted_data.get("grand_total") or 0.0,
            processing_status="COMPLETED",
            calculation_status=verification_results["calculation_status"],
            review_status="PENDING_REVIEW",
            overall_confidence=extracted_data.get("overall_confidence", 0.85),
            is_demo=False,
            is_duplicate=is_dup,
            duplicate_of_id=dup_id,
            duplicate_reason=dup_reason,
            raw_extracted_data=raw_json,
            has_user_corrections=False,
            original_filename=original_filename,
            stored_path=stored_path,
            mime_type=file.content_type,
            page_count=extracted_data.get("page_count", 1),
            file_hash=file_hash,
        )
        db.add(invoice)
        db.flush()

        # Add Line Items
        for idx, item in enumerate(extracted_data.get("line_items", [])):
            li = InvoiceLineItem(
                invoice_id=invoice.id,
                item_name=item.get("item_name", "Item"),
                hsn_code=item.get("hsn_code"),
                quantity=item.get("quantity", 1.0),
                unit_price=item.get("unit_price", 0.0),
                discount=item.get("discount", 0.0),
                tax_rate=item.get("tax_rate", 18.0),
                tax_amount=item.get("tax_amount", 0.0),
                line_total=item.get("line_total", 0.0),
                confidence=item.get("confidence", 0.90),
                order_index=idx,
            )
            db.add(li)

        # Add Taxes
        for tax in extracted_data.get("taxes", []):
            t = InvoiceTax(
                invoice_id=invoice.id,
                tax_type=tax.get("tax_type", "GST"),
                rate=tax.get("rate"),
                taxable_amount=tax.get("taxable_amount"),
                tax_amount=tax.get("tax_amount", 0.0),
            )
            db.add(t)

        # Add Validation Issues
        for issue in verification_results["issues"]:
            vi = InvoiceValidationIssue(
                invoice_id=invoice.id,
                severity=issue["severity"],
                issue_type=issue["issue_type"],
                field_name=issue.get("field_name"),
                line_item_index=issue.get("line_item_index"),
                message=issue["message"],
                extracted_value=issue.get("extracted_value"),
                expected_value=issue.get("expected_value"),
            )
            db.add(vi)

        db.commit()
        db.refresh(invoice)
        return invoice
    except HTTPException:
        # Always remove temporary saved file on client HTTP errors to prevent orphaned files
        if stored_path and os.path.exists(stored_path):
            try:
                os.remove(stored_path)
            except OSError:
                pass
        raise
    except Exception as e:
        logger.error(f"Unexpected error during invoice upload processing: {e}", exc_info=True)
        # Always remove temporary saved file on unexpected failures
        if stored_path and os.path.exists(stored_path):
            try:
                os.remove(stored_path)
            except OSError:
                pass
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process and store invoice document due to an internal server error.",
        ) from e

@router.get("", response_model=List[InvoiceOut])
def list_invoices(
    search: Optional[str] = None,
    status: Optional[str] = Query(None, description="ALL, CONSISTENT, DISCREPANCY, PENDING, VERIFIED"),
    sort_by: Optional[str] = Query("date_desc", description="date_desc, date_asc, total_desc, total_asc, vendor_asc"),
    include_demo: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Invoice).filter(Invoice.user_id == current_user.id)

    if not include_demo:
        query = query.filter(Invoice.is_demo == False)

    if status and status.upper() != "ALL":
        s = status.upper()
        if s == "CONSISTENT":
            query = query.filter(Invoice.calculation_status == "MATH_CONSISTENT")
        elif s == "DISCREPANCY":
            query = query.filter(Invoice.calculation_status == "MATH_DISCREPANCY")
        elif s == "PENDING":
            query = query.filter(Invoice.review_status == "PENDING_REVIEW")
        elif s == "VERIFIED":
            query = query.filter(Invoice.review_status == "HUMAN_CONFIRMED")

    if search:
        s = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Invoice.invoice_number.ilike(s),
                Invoice.vendor_name.ilike(s),
                Invoice.vendor_gstin.ilike(s),
            )
        )

    # Sorting
    if sort_by == "date_asc":
        query = query.order_by(asc(Invoice.invoice_date), asc(Invoice.created_at))
    elif sort_by == "total_desc":
        query = query.order_by(desc(Invoice.grand_total))
    elif sort_by == "total_asc":
        query = query.order_by(asc(Invoice.grand_total))
    elif sort_by == "vendor_asc":
        query = query.order_by(asc(Invoice.vendor_name))
    else:  # Default date_desc
        query = query.order_by(desc(Invoice.created_at))

    return query.all()

@router.get("/{id}", response_model=InvoiceOut)
def get_invoice(
    id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invoice = db.query(Invoice).filter(Invoice.id == id, Invoice.user_id == current_user.id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    return invoice

@router.put("/{id}", response_model=InvoiceOut)
def update_invoice(
    id: str,
    invoice_in: InvoiceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invoice = db.query(Invoice).filter(Invoice.id == id, Invoice.user_id == current_user.id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    # Audit & Track Changes in InvoiceCorrectionHistory
    updates = invoice_in.model_dump(exclude_unset=True, exclude={"line_items"})
    has_changes = False

    for field, new_val in updates.items():
        old_val = getattr(invoice, field)
        if str(old_val) != str(new_val):
            has_changes = True
            history_record = InvoiceCorrectionHistory(
                invoice_id=invoice.id,
                user_id=current_user.id,
                field_name=field,
                old_value=str(old_val) if old_val is not None else None,
                new_value=str(new_val) if new_val is not None else None,
                reason="User manual adjustment in review editor",
            )
            db.add(history_record)
            setattr(invoice, field, new_val)

    # If line items are provided, replace them and audit
    if invoice_in.line_items is not None:
        has_changes = True
        db.query(InvoiceLineItem).filter(InvoiceLineItem.invoice_id == invoice.id).delete()
        for idx, item in enumerate(invoice_in.line_items):
            li = InvoiceLineItem(
                invoice_id=invoice.id,
                item_name=item.item_name,
                hsn_code=item.hsn_code,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount=item.discount or 0.0,
                tax_rate=item.tax_rate or 18.0,
                tax_amount=item.tax_amount or 0.0,
                line_total=item.line_total,
                confidence=item.confidence or 1.0,
                order_index=idx,
            )
            db.add(li)

    if has_changes:
        invoice.has_user_corrections = True

    # Re-run duplicate detection with new values
    is_dup, dup_id, dup_reason = duplicate_detector.check_duplicate(
        db=db,
        user_id=current_user.id,
        file_hash=invoice.file_hash,
        vendor_name=invoice.vendor_name,
        vendor_gstin=invoice.vendor_gstin,
        invoice_number=invoice.invoice_number,
        invoice_date=invoice.invoice_date,
        grand_total=float(invoice.grand_total or 0.0),
        exclude_invoice_id=invoice.id,
    )
    invoice.is_duplicate = is_dup
    invoice.duplicate_of_id = dup_id
    invoice.duplicate_reason = dup_reason

    # Re-run verification checks
    check_payload = {
        "invoice_number": invoice.invoice_number,
        "invoice_date": invoice.invoice_date,
        "vendor_name": invoice.vendor_name,
        "subtotal": float(invoice.subtotal or 0.0),
        "discount_amount": float(invoice.discount_amount or 0.0),
        "taxable_amount": float(invoice.taxable_amount or 0.0),
        "cgst_amount": float(invoice.cgst_amount or 0.0),
        "sgst_amount": float(invoice.sgst_amount or 0.0),
        "igst_amount": float(invoice.igst_amount or 0.0),
        "other_charges": float(invoice.other_charges or 0.0),
        "round_off": float(invoice.round_off or 0.0),
        "grand_total": float(invoice.grand_total or 0.0),
        "line_items": [
            {
                "item_name": it.item_name,
                "quantity": float(it.quantity or 1),
                "unit_price": float(it.unit_price or 0),
                "discount": float(it.discount or 0),
                "line_total": float(it.line_total or 0),
            }
            for it in invoice.line_items
        ],
    }
    verification_results = verification_engine.verify_invoice(check_payload)
    invoice.calculation_status = verification_results["calculation_status"]

    # Refresh issues
    db.query(InvoiceValidationIssue).filter(InvoiceValidationIssue.invoice_id == invoice.id).delete()
    for issue in verification_results["issues"]:
        vi = InvoiceValidationIssue(
            invoice_id=invoice.id,
            severity=issue["severity"],
            issue_type=issue["issue_type"],
            field_name=issue.get("field_name"),
            line_item_index=issue.get("line_item_index"),
            message=issue["message"],
            extracted_value=issue.get("extracted_value"),
            expected_value=issue.get("expected_value"),
        )
        db.add(vi)

    db.commit()
    db.refresh(invoice)
    return invoice

@router.post("/{id}/recalculate", response_model=RecalculateResponse)
def recalculate_invoice(
    id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Evaluates current invoice calculations without silently altering data.
    Updates calculation_status and issues in DB, and returns suggestions
    requiring explicit user approval before application.
    """
    invoice = db.query(Invoice).filter(Invoice.id == id, Invoice.user_id == current_user.id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    check_payload = {
        "invoice_number": invoice.invoice_number,
        "invoice_date": invoice.invoice_date,
        "vendor_name": invoice.vendor_name,
        "subtotal": float(invoice.subtotal or 0.0),
        "discount_amount": float(invoice.discount_amount or 0.0),
        "taxable_amount": float(invoice.taxable_amount or 0.0),
        "cgst_amount": float(invoice.cgst_amount or 0.0),
        "sgst_amount": float(invoice.sgst_amount or 0.0),
        "igst_amount": float(invoice.igst_amount or 0.0),
        "other_charges": float(invoice.other_charges or 0.0),
        "round_off": float(invoice.round_off or 0.0),
        "grand_total": float(invoice.grand_total or 0.0),
        "line_items": [
            {
                "item_name": it.item_name,
                "quantity": float(it.quantity or 1),
                "unit_price": float(it.unit_price or 0),
                "discount": float(it.discount or 0),
                "line_total": float(it.line_total or 0),
            }
            for it in invoice.line_items
        ],
    }

    results = verification_engine.verify_invoice(check_payload)

    # Update invoice calculation status and validation issues
    invoice.calculation_status = results["calculation_status"]
    db.query(InvoiceValidationIssue).filter(InvoiceValidationIssue.invoice_id == invoice.id).delete()
    for issue in results["issues"]:
        vi = InvoiceValidationIssue(
            invoice_id=invoice.id,
            severity=issue["severity"],
            issue_type=issue["issue_type"],
            field_name=issue.get("field_name"),
            line_item_index=issue.get("line_item_index"),
            message=issue["message"],
            extracted_value=issue.get("extracted_value"),
            expected_value=issue.get("expected_value"),
        )
        db.add(vi)

    db.commit()

    return RecalculateResponse(
        calculation_status=results["calculation_status"],
        calculated_grand_total=results["calculated_grand_total"],
        has_discrepancy=results.get("has_discrepancy", False),
        issues=results["issues"],
        suggestions=results.get("suggestions", []),
    )

@router.post("/recalculate-preview", response_model=RecalculateResponse)
def recalculate_preview(payload: RecalculatePreviewRequest):
    """
    Stateless calculation check for in-flight invoice edits.
    Does not touch the database.
    """
    check_payload = {
        "subtotal": payload.subtotal,
        "discount_amount": payload.discount_amount,
        "taxable_amount": payload.taxable_amount,
        "cgst_amount": payload.cgst_amount,
        "sgst_amount": payload.sgst_amount,
        "igst_amount": payload.igst_amount,
        "other_charges": payload.other_charges,
        "round_off": payload.round_off,
        "grand_total": payload.grand_total,
        "line_items": [
            {
                "item_name": it.item_name,
                "quantity": it.quantity,
                "unit_price": it.unit_price,
                "discount": it.discount or 0.0,
                "line_total": it.line_total,
            }
            for it in (payload.line_items or [])
        ],
    }
    results = verification_engine.verify_invoice(check_payload)
    return RecalculateResponse(
        calculation_status=results["calculation_status"],
        calculated_grand_total=results["calculated_grand_total"],
        has_discrepancy=results.get("has_discrepancy", False),
        issues=results["issues"],
        suggestions=results.get("suggestions", []),
    )

@router.post("/{id}/reprocess", response_model=InvoiceOut)
def reprocess_invoice(
    id: str,
    reprocess_req: ReprocessRequest = ReprocessRequest(),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Re-runs OCR and layout extraction on the saved document file.
    Guards user corrections: If manual corrections exist and force_overwrite_corrections
    is False, returns HTTP 409 Conflict with clear warning.
    """
    invoice = db.query(Invoice).filter(Invoice.id == id, Invoice.user_id == current_user.id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    if not invoice.stored_path or not os.path.exists(invoice.stored_path):
        raise HTTPException(status_code=400, detail="Original document file not found on disk.")

    # Check for manual user corrections
    if invoice.has_user_corrections and not reprocess_req.force_overwrite_corrections:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This invoice has manual user corrections. Reprocessing will overwrite your edits. To proceed, confirm and set force_overwrite_corrections=True.",
        )

    # Log reprocess event in correction history
    if invoice.has_user_corrections:
        history = InvoiceCorrectionHistory(
            invoice_id=invoice.id,
            user_id=current_user.id,
            field_name="ALL",
            old_value="User edited values",
            new_value="Overwritten with fresh OCR extraction",
            reason="User confirmed OCR reprocess overwrite",
        )
        db.add(history)

    # Run OCR again
    extracted = ocr_pipeline.extract_document(invoice.stored_path, invoice.mime_type or "application/pdf")
    verification_results = verification_engine.verify_invoice(extracted)

    # Update top-level fields
    invoice.invoice_number = extracted.get("invoice_number")
    invoice.invoice_date = extracted.get("invoice_date")
    invoice.due_date = extracted.get("due_date")
    invoice.vendor_name = extracted.get("vendor_name")
    invoice.vendor_address = extracted.get("vendor_address")
    invoice.vendor_gstin = extracted.get("vendor_gstin")
    invoice.vendor_phone = extracted.get("vendor_phone")
    invoice.vendor_email = extracted.get("vendor_email")
    invoice.customer_gstin = extracted.get("customer_gstin")
    invoice.subtotal = extracted.get("subtotal") or 0.0
    invoice.discount_amount = extracted.get("discount_amount") or 0.0
    invoice.taxable_amount = extracted.get("taxable_amount") or 0.0
    invoice.cgst_amount = extracted.get("cgst_amount") or 0.0
    invoice.sgst_amount = extracted.get("sgst_amount") or 0.0
    invoice.igst_amount = extracted.get("igst_amount") or 0.0
    invoice.round_off = extracted.get("round_off") or 0.0
    invoice.grand_total = extracted.get("grand_total") or 0.0
    invoice.calculation_status = verification_results["calculation_status"]
    invoice.review_status = "PENDING_REVIEW"
    invoice.has_user_corrections = False
    invoice.raw_extracted_data = json.dumps(extracted, default=str)

    # Replace line items
    db.query(InvoiceLineItem).filter(InvoiceLineItem.invoice_id == invoice.id).delete()
    for idx, item in enumerate(extracted.get("line_items", [])):
        li = InvoiceLineItem(
            invoice_id=invoice.id,
            item_name=item.get("item_name", "Item"),
            hsn_code=item.get("hsn_code"),
            quantity=item.get("quantity", 1.0),
            unit_price=item.get("unit_price", 0.0),
            discount=item.get("discount", 0.0),
            tax_rate=item.get("tax_rate", 18.0),
            tax_amount=item.get("tax_amount", 0.0),
            line_total=item.get("line_total", 0.0),
            confidence=item.get("confidence", 0.90),
            order_index=idx,
        )
        db.add(li)

    # Replace validation issues
    db.query(InvoiceValidationIssue).filter(InvoiceValidationIssue.invoice_id == invoice.id).delete()
    for issue in verification_results["issues"]:
        vi = InvoiceValidationIssue(
            invoice_id=invoice.id,
            severity=issue["severity"],
            issue_type=issue["issue_type"],
            field_name=issue.get("field_name"),
            line_item_index=issue.get("line_item_index"),
            message=issue["message"],
            extracted_value=issue.get("extracted_value"),
            expected_value=issue.get("expected_value"),
        )
        db.add(vi)

    db.commit()
    db.refresh(invoice)
    return invoice

@router.post("/{id}/confirm-review", response_model=InvoiceOut)
def confirm_review(
    id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invoice = db.query(Invoice).filter(Invoice.id == id, Invoice.user_id == current_user.id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    invoice.review_status = "HUMAN_CONFIRMED"
    db.commit()
    db.refresh(invoice)
    return invoice

@router.get("/{id}/file")
def get_invoice_file(
    id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invoice = db.query(Invoice).filter(Invoice.id == id, Invoice.user_id == current_user.id).first()
    if not invoice or not invoice.stored_path or not os.path.exists(invoice.stored_path):
        raise HTTPException(status_code=404, detail="File not found.")

    return FileResponse(
        path=invoice.stored_path,
        media_type=invoice.mime_type or "application/octet-stream",
        filename=invoice.original_filename or "invoice_document",
    )

@router.delete("/{id}")
def delete_invoice(
    id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    invoice = db.query(Invoice).filter(Invoice.id == id, Invoice.user_id == current_user.id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    # Remove stored file from disk if present
    if invoice.stored_path and os.path.exists(invoice.stored_path):
        try:
            os.remove(invoice.stored_path)
        except Exception:
            pass

    db.delete(invoice)
    db.commit()
    return {"message": "Invoice deleted successfully."}

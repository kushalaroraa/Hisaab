import json
import logging
import os
from typing import List, Optional

from fastapi import APIRouter, Body, Depends, File, HTTPException, Query, Response, UploadFile, status
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.invoice import (
    Invoice,
    InvoiceCorrectionHistory,
    InvoiceLineItem,
    InvoiceTax,
    InvoiceValidationIssue,
)
from app.models.user import User
from app.schemas.invoice import (
    InvoiceOut,
    InvoiceUpdate,
    RecalculatePreviewRequest,
    RecalculateResponse,
    ReprocessRequest,
)
from app.services.duplicate_detector import duplicate_detector
from app.services.ocr import ocr_pipeline
from app.services.storage import (
    StorageConfigurationError,
    StorageUnavailableError,
    storage_service,
)
from app.services.verification import verification_engine

logger = logging.getLogger("hisab.invoices")

ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
}
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}

router = APIRouter(prefix="/invoices", tags=["Invoices"])


def _build_verification_payload(invoice: Invoice) -> dict:
    return {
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
                "quantity": float(it.quantity or 0.0),
                "unit_price": float(it.unit_price or 0.0),
                "discount": float(it.discount or 0.0),
                "line_total": float(it.line_total or 0.0),
            }
            for it in invoice.line_items
        ],
    }


def _values_differ(old_val, new_val) -> bool:
    if old_val is None and new_val is None:
        return False
    if isinstance(new_val, (int, float)) or (
        old_val is not None and type(old_val).__name__ == "Decimal"
    ):
        try:
            return abs(float(old_val or 0.0) - float(new_val or 0.0)) > 1e-4
        except (TypeError, ValueError):
            pass
    return str(old_val or "").strip() != str(new_val or "").strip()


def _sync_invoice_taxes(db: Session, invoice: Invoice) -> None:
    db.query(InvoiceTax).filter(InvoiceTax.invoice_id == invoice.id).delete()
    taxable_base = float(invoice.taxable_amount or invoice.subtotal or 0.0)
    for tax_type, amount in (
        ("CGST", float(invoice.cgst_amount or 0.0)),
        ("SGST", float(invoice.sgst_amount or 0.0)),
        ("IGST", float(invoice.igst_amount or 0.0)),
    ):
        if amount > 0:
            inferred_rate = round((amount / taxable_base) * 100.0, 2) if taxable_base > 0 else None
            db.add(
                InvoiceTax(
                    invoice_id=invoice.id,
                    tax_type=tax_type,
                    rate=inferred_rate,
                    taxable_amount=taxable_base,
                    tax_amount=amount,
                )
            )


def _apply_invoice_updates(
    db: Session,
    invoice: Invoice,
    invoice_in: InvoiceUpdate,
    current_user: User,
) -> None:
    """
    Applies field and line-item updates, logs detailed correction history,
    recalculates dependent totals if omitted, and re-runs verification checks
    without mutating review_status unless explicitly requested.
    """
    updates = invoice_in.model_dump(exclude_unset=True, exclude={"line_items", "calculation_status"})
    has_changes = False

    for field, new_val in updates.items():
        old_val = getattr(invoice, field)
        if _values_differ(old_val, new_val):
            has_changes = True
            db.add(
                InvoiceCorrectionHistory(
                    invoice_id=invoice.id,
                    user_id=current_user.id,
                    field_name=field,
                    old_value=str(old_val) if old_val is not None else None,
                    new_value=str(new_val) if new_val is not None else None,
                    reason="User manual adjustment in review editor",
                )
            )
            setattr(invoice, field, new_val)

    # Replace line items if supplied, recording field-level audit diffs
    if invoice_in.line_items is not None:
        old_items = list(invoice.line_items or [])
        new_items = list(invoice_in.line_items)

        max_len = max(len(old_items), len(new_items))
        for idx in range(max_len):
            if idx >= len(old_items):
                has_changes = True
                ni = new_items[idx]
                db.add(
                    InvoiceCorrectionHistory(
                        invoice_id=invoice.id,
                        user_id=current_user.id,
                        field_name=f"line_item[{idx}]",
                        old_value=None,
                        new_value=f"{ni.item_name} ({ni.quantity} × {ni.unit_price:.2f} = {ni.line_total:.2f})",
                        reason="Added line item in review editor",
                    )
                )
            elif idx >= len(new_items):
                has_changes = True
                oi = old_items[idx]
                db.add(
                    InvoiceCorrectionHistory(
                        invoice_id=invoice.id,
                        user_id=current_user.id,
                        field_name=f"line_item[{idx}]",
                        old_value=f"{oi.item_name} ({float(oi.quantity or 0)} × {float(oi.unit_price or 0):.2f} = {float(oi.line_total or 0):.2f})",
                        new_value=None,
                        reason="Removed line item in review editor",
                    )
                )
            else:
                oi = old_items[idx]
                ni = new_items[idx]
                for attr in ("item_name", "hsn_code", "quantity", "unit_price", "discount", "tax_rate", "line_total"):
                    ov = getattr(oi, attr)
                    nv = getattr(ni, attr)
                    if _values_differ(ov, nv):
                        has_changes = True
                        db.add(
                            InvoiceCorrectionHistory(
                                invoice_id=invoice.id,
                                user_id=current_user.id,
                                field_name=f"line_item[{idx}].{attr}",
                                old_value=str(ov) if ov is not None else None,
                                new_value=str(nv) if nv is not None else None,
                                reason="User manual line-item adjustment",
                            )
                        )

        db.query(InvoiceLineItem).filter(InvoiceLineItem.invoice_id == invoice.id).delete()
        for idx, item in enumerate(new_items):
            db.add(
                InvoiceLineItem(
                    invoice_id=invoice.id,
                    item_name=item.item_name,
                    hsn_code=item.hsn_code,
                    quantity=item.quantity,
                    unit_price=item.unit_price,
                    discount=item.discount or 0.0,
                    tax_rate=item.tax_rate if item.tax_rate is not None else 18.0,
                    tax_amount=item.tax_amount or 0.0,
                    line_total=item.line_total,
                    confidence=item.confidence if item.confidence is not None else 1.0,
                    order_index=idx,
                )
            )
        db.flush()
        db.expire(invoice, ["line_items"])

        # Recalculate dependent subtotal/taxable/grand_total when line items changed and caller didn't supply them
        items_sum = round(sum(float(it.line_total or 0.0) for it in new_items), 2)
        if "subtotal" not in updates:
            invoice.subtotal = items_sum
        if "taxable_amount" not in updates:
            disc = float(invoice.discount_amount or 0.0)
            invoice.taxable_amount = max(0.0, round(float(invoice.subtotal or 0.0) - disc, 2))
        if "grand_total" not in updates:
            invoice.grand_total = round(
                float(invoice.taxable_amount or 0.0)
                + float(invoice.cgst_amount or 0.0)
                + float(invoice.sgst_amount or 0.0)
                + float(invoice.igst_amount or 0.0)
                + float(invoice.other_charges or 0.0)
                + float(invoice.round_off or 0.0),
                2,
            )

    elif any(f in updates for f in ("subtotal", "discount_amount", "cgst_amount", "sgst_amount", "igst_amount", "other_charges", "round_off")):
        # Keep taxable_amount synchronized if subtotal or discount changed without explicit taxable_amount
        if "taxable_amount" not in updates:
            invoice.taxable_amount = max(
                0.0,
                round(float(invoice.subtotal or 0.0) - float(invoice.discount_amount or 0.0), 2),
            )

    if any(f in updates for f in ("cgst_amount", "sgst_amount", "igst_amount", "taxable_amount", "subtotal")):
        _sync_invoice_taxes(db, invoice)

    if has_changes:
        invoice.has_user_corrections = True

    # Re-run duplicate detection with updated values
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

    # Flush pending ORM updates and re-verify math using the updated line items
    db.flush()
    db.expire(invoice, ["line_items"])
    check_payload = _build_verification_payload(invoice)
    verification_results = verification_engine.verify_invoice(check_payload)
    invoice.calculation_status = verification_results["calculation_status"]

    db.query(InvoiceValidationIssue).filter(InvoiceValidationIssue.invoice_id == invoice.id).delete()
    for issue in verification_results["issues"]:
        db.add(
            InvoiceValidationIssue(
                invoice_id=invoice.id,
                severity=issue["severity"],
                issue_type=issue["issue_type"],
                field_name=issue.get("field_name"),
                line_item_index=issue.get("line_item_index"),
                message=issue["message"],
                extracted_value=issue.get("extracted_value"),
                expected_value=issue.get("expected_value"),
            )
        )


@router.post("/upload", response_model=InvoiceOut)
async def upload_invoice(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Ingests PDF or image invoice, runs OCR & text extraction,
    executes mathematical validation, checks multi-signal duplicates,
    stores original file in Cloudinary (or local fallback in dev/tests),
    and persists normalized invoice record with raw OCR state.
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

    temp_path: Optional[str] = None
    stored_meta: Optional[dict] = None

    try:
        # 1. Buffer upload into temp file for validation & OCR
        temp_path, original_filename, file_size, file_hash = await storage_service.read_to_temp(file)

        if file_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded file is empty. Please upload a valid invoice document.",
            )

        is_pdf = (ext == ".pdf") or (content_type == "application/pdf")
        if is_pdf:
            try:
                import fitz

                test_doc = fitz.open(temp_path)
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
            img = ocr_pipeline.read_image_safely(temp_path)
            if img is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="The uploaded image file is corrupted or unreadable.",
                )

        # 2. Run OCR & Extraction Pipeline
        extracted_data = ocr_pipeline.extract_document(temp_path, file.content_type)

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

        # 5. Persist original document in Cloudinary (or local dev fallback)
        stored_meta = storage_service.store_file(
            temp_path=temp_path,
            original_filename=original_filename,
            mime_type=file.content_type,
            user_id=current_user.id,
        )

        raw_json = json.dumps(extracted_data, default=str)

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
            stored_path=stored_meta.get("stored_path"),
            storage_provider=stored_meta.get("storage_provider", "local"),
            cloudinary_public_id=stored_meta.get("cloudinary_public_id"),
            cloudinary_secure_url=stored_meta.get("cloudinary_secure_url"),
            cloudinary_resource_type=stored_meta.get("cloudinary_resource_type"),
            file_size=file_size,
            mime_type=file.content_type,
            page_count=extracted_data.get("page_count", 1),
            file_hash=file_hash,
        )
        db.add(invoice)
        db.flush()

        for idx, item in enumerate(extracted_data.get("line_items", [])):
            db.add(
                InvoiceLineItem(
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
            )

        for tax in extracted_data.get("taxes", []):
            db.add(
                InvoiceTax(
                    invoice_id=invoice.id,
                    tax_type=tax.get("tax_type", "GST"),
                    rate=tax.get("rate"),
                    taxable_amount=tax.get("taxable_amount"),
                    tax_amount=tax.get("tax_amount", 0.0),
                )
            )

        for issue in verification_results["issues"]:
            db.add(
                InvoiceValidationIssue(
                    invoice_id=invoice.id,
                    severity=issue["severity"],
                    issue_type=issue["issue_type"],
                    field_name=issue.get("field_name"),
                    line_item_index=issue.get("line_item_index"),
                    message=issue["message"],
                    extracted_value=issue.get("extracted_value"),
                    expected_value=issue.get("expected_value"),
                )
            )

        db.commit()
        db.refresh(invoice)
        return invoice
    except HTTPException:
        raise
    except StorageConfigurationError as exc:
        logger.error("Storage configuration error during upload: %s", exc)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except StorageUnavailableError as exc:
        logger.error("Storage upload error: %s", exc)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to store invoice document in cloud storage. Please try again.",
        ) from exc
    except Exception as e:
        logger.error(f"Unexpected error during invoice upload processing: {e}", exc_info=True)
        db.rollback()
        if stored_meta:
            try:
                storage_service.delete_asset(
                    cloudinary_public_id=stored_meta.get("cloudinary_public_id"),
                    cloudinary_resource_type=stored_meta.get("cloudinary_resource_type"),
                    stored_path=stored_meta.get("stored_path"),
                )
            except Exception:
                logger.warning("Cleanup of stored asset after DB failure failed", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process and store invoice document due to an internal server error.",
        ) from e
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass


@router.get("", response_model=List[InvoiceOut])
def list_invoices(
    search: Optional[str] = None,
    status: Optional[str] = Query(None, description="ALL, CONSISTENT, DISCREPANCY, INCOMPLETE, PENDING, VERIFIED"),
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
        elif s == "INCOMPLETE":
            query = query.filter(Invoice.calculation_status == "INCOMPLETE_DATA")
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

    if sort_by == "date_asc":
        query = query.order_by(asc(Invoice.invoice_date), asc(Invoice.created_at))
    elif sort_by == "total_desc":
        query = query.order_by(desc(Invoice.grand_total))
    elif sort_by == "total_asc":
        query = query.order_by(asc(Invoice.grand_total))
    elif sort_by == "vendor_asc":
        query = query.order_by(asc(Invoice.vendor_name))
    else:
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

    _apply_invoice_updates(db, invoice, invoice_in, current_user)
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
    Evaluates current persisted invoice calculations without altering data.
    Updates calculation_status and issues in DB independently of review_status.
    """
    invoice = db.query(Invoice).filter(Invoice.id == id, Invoice.user_id == current_user.id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    check_payload = _build_verification_payload(invoice)
    results = verification_engine.verify_invoice(check_payload)

    invoice.calculation_status = results["calculation_status"]
    db.query(InvoiceValidationIssue).filter(InvoiceValidationIssue.invoice_id == invoice.id).delete()
    for issue in results["issues"]:
        db.add(
            InvoiceValidationIssue(
                invoice_id=invoice.id,
                severity=issue["severity"],
                issue_type=issue["issue_type"],
                field_name=issue.get("field_name"),
                line_item_index=issue.get("line_item_index"),
                message=issue["message"],
                extracted_value=issue.get("extracted_value"),
                expected_value=issue.get("expected_value"),
            )
        )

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
        "invoice_number": "preview",
        "invoice_date": "preview",
        "vendor_name": "preview",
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
    Re-runs OCR and layout extraction on the saved document from Cloudinary (or local dev fallback).
    Guards user corrections: If manual corrections exist and force_overwrite_corrections
    is False, returns HTTP 409 Conflict with clear warning.
    """
    invoice = db.query(Invoice).filter(Invoice.id == id, Invoice.user_id == current_user.id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    if invoice.has_user_corrections and not reprocess_req.force_overwrite_corrections:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This invoice has manual user corrections. Reprocessing will overwrite your edits. To proceed, confirm and set force_overwrite_corrections=True.",
        )

    temp_path: Optional[str] = None
    try:
        temp_path = storage_service.download_to_temp(invoice)
        extracted = ocr_pipeline.extract_document(temp_path, invoice.mime_type or "application/pdf")
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Original document file not found in storage.")
    except StorageUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass

    if invoice.has_user_corrections:
        db.add(
            InvoiceCorrectionHistory(
                invoice_id=invoice.id,
                user_id=current_user.id,
                field_name="ALL",
                old_value="User edited values",
                new_value="Overwritten with fresh OCR extraction",
                reason="User confirmed OCR reprocess overwrite",
            )
        )

    verification_results = verification_engine.verify_invoice(extracted)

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
    invoice.overall_confidence = extracted.get("overall_confidence", 0.85)
    invoice.calculation_status = verification_results["calculation_status"]
    invoice.review_status = "PENDING_REVIEW"
    invoice.has_user_corrections = False
    invoice.raw_extracted_data = json.dumps(extracted, default=str)

    db.query(InvoiceLineItem).filter(InvoiceLineItem.invoice_id == invoice.id).delete()
    for idx, item in enumerate(extracted.get("line_items", [])):
        db.add(
            InvoiceLineItem(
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
        )

    db.query(InvoiceTax).filter(InvoiceTax.invoice_id == invoice.id).delete()
    for tax in extracted.get("taxes", []):
        db.add(
            InvoiceTax(
                invoice_id=invoice.id,
                tax_type=tax.get("tax_type", "GST"),
                rate=tax.get("rate"),
                taxable_amount=tax.get("taxable_amount"),
                tax_amount=tax.get("tax_amount", 0.0),
            )
        )

    db.query(InvoiceValidationIssue).filter(InvoiceValidationIssue.invoice_id == invoice.id).delete()
    for issue in verification_results["issues"]:
        db.add(
            InvoiceValidationIssue(
                invoice_id=invoice.id,
                severity=issue["severity"],
                issue_type=issue["issue_type"],
                field_name=issue.get("field_name"),
                line_item_index=issue.get("line_item_index"),
                message=issue["message"],
                extracted_value=issue.get("extracted_value"),
                expected_value=issue.get("expected_value"),
            )
        )

    db.commit()
    db.refresh(invoice)
    return invoice


@router.post("/{id}/confirm-review", response_model=InvoiceOut)
def confirm_review(
    id: str,
    invoice_in: Optional[InvoiceUpdate] = Body(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Confirms human verification status (HUMAN_CONFIRMED) while saving any pending edits first
    and keeping mathematical calculation_status strictly independent.
    """
    invoice = db.query(Invoice).filter(Invoice.id == id, Invoice.user_id == current_user.id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    if invoice_in is not None:
        _apply_invoice_updates(db, invoice, invoice_in, current_user)

    invoice.review_status = "HUMAN_CONFIRMED"
    db.commit()
    db.refresh(invoice)
    return invoice


@router.get("/{id}/file")
def get_invoice_file(
    id: str,
    download: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Streams the exact original uploaded PDF or image from Cloudinary (or local dev fallback)
    only for the authenticated invoice owner.
    """
    invoice = db.query(Invoice).filter(Invoice.id == id, Invoice.user_id == current_user.id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    try:
        file_bytes = storage_service.fetch_file_bytes(invoice)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Original document file not found.")
    except StorageUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

    safe_filename = (invoice.original_filename or "invoice_document").replace('"', "")
    disposition = "attachment" if download else "inline"

    return Response(
        content=file_bytes,
        media_type=invoice.mime_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'{disposition}; filename="{safe_filename}"',
            "Cache-Control": "private, max-age=300",
        },
    )


@router.delete("/{id}")
def delete_invoice(
    id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Deletes an invoice and all related DB records plus its Cloudinary/local asset.
    Safely prevents inconsistent DB/Cloudinary states on transient storage failures.
    """
    invoice = db.query(Invoice).filter(Invoice.id == id, Invoice.user_id == current_user.id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    cloudinary_public_id = invoice.cloudinary_public_id
    cloudinary_resource_type = invoice.cloudinary_resource_type
    stored_path = invoice.stored_path

    # Clear duplicate pointers referencing this invoice before deleting
    db.query(Invoice).filter(
        Invoice.user_id == current_user.id,
        Invoice.duplicate_of_id == invoice.id,
    ).update(
        {
            "duplicate_of_id": None,
            "is_duplicate": False,
            "duplicate_reason": None,
        },
        synchronize_session=False,
    )

    # Flush DB delete first so constraint errors fail before deleting remote file
    db.delete(invoice)
    db.flush()

    try:
        storage_service.delete_asset(
            cloudinary_public_id=cloudinary_public_id,
            cloudinary_resource_type=cloudinary_resource_type,
            stored_path=stored_path,
        )
    except StorageUnavailableError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.critical(
            "Database commit failed during invoice %s deletion after asset %s cleanup: %s",
            id,
            cloudinary_public_id or stored_path,
            exc,
            exc_info=True,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to finalize invoice deletion. Please retry.",
        ) from exc

    return {"message": "Invoice deleted successfully."}

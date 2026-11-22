from typing import Optional, Tuple
from sqlalchemy.orm import Session
from app.models.invoice import Invoice

class DuplicateDetector:
    """
    Multi-signal duplicate detection for invoices.
    Evaluates:
      1. Exact File Hash (SHA-256)
      2. Vendor + Invoice Number + Invoice Date
      3. Vendor + Invoice Date + Grand Total
    Does not destroy or silently block data; flags the invoice with a clear warning
    and references the conflicting invoice ID.
    """

    @staticmethod
    def check_duplicate(
        db: Session,
        user_id: str,
        file_hash: Optional[str] = None,
        vendor_name: Optional[str] = None,
        vendor_gstin: Optional[str] = None,
        invoice_number: Optional[str] = None,
        invoice_date: Optional[str] = None,
        grand_total: Optional[float] = None,
        exclude_invoice_id: Optional[str] = None,
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Returns (is_duplicate, duplicate_of_id, duplicate_reason)
        """
        query = db.query(Invoice).filter(Invoice.user_id == user_id)
        if exclude_invoice_id:
            query = query.filter(Invoice.id != exclude_invoice_id)

        # 1. Exact File Hash
        if file_hash:
            exact_file = query.filter(Invoice.file_hash == file_hash).first()
            if exact_file:
                return (
                    True,
                    exact_file.id,
                    f"Exact duplicate file hash detected. Same document uploaded as Invoice #{exact_file.invoice_number or exact_file.id[:8]}.",
                )

        # 2. Vendor + Invoice Number + Invoice Date
        if invoice_number and invoice_date and (vendor_name or vendor_gstin):
            v_filter = []
            if vendor_gstin:
                v_filter.append(Invoice.vendor_gstin == vendor_gstin)
            if vendor_name:
                v_filter.append(Invoice.vendor_name.ilike(vendor_name.strip()))

            from sqlalchemy import or_
            match_inv_num = query.filter(
                Invoice.invoice_number.ilike(invoice_number.strip()),
                Invoice.invoice_date == invoice_date.strip(),
                or_(*v_filter),
            ).first()

            if match_inv_num:
                return (
                    True,
                    match_inv_num.id,
                    f"Conflicting invoice found with identical Vendor, Invoice #{invoice_number}, and Date ({invoice_date}).",
                )

        # 3. Vendor + Invoice Date + Grand Total
        if grand_total is not None and grand_total > 0 and invoice_date and (vendor_name or vendor_gstin):
            v_filter = []
            if vendor_gstin:
                v_filter.append(Invoice.vendor_gstin == vendor_gstin)
            if vendor_name:
                v_filter.append(Invoice.vendor_name.ilike(vendor_name.strip()))

            from sqlalchemy import or_
            candidates = query.filter(
                Invoice.invoice_date == invoice_date.strip(),
                or_(*v_filter),
            ).all()

            for cand in candidates:
                cand_total = float(cand.grand_total or 0.0)
                if abs(cand_total - grand_total) < 0.01:
                    return (
                        True,
                        cand.id,
                        f"Potential duplicate: identical Vendor, Date ({invoice_date}), and Total (₹{grand_total:.2f}) found on Invoice #{cand.invoice_number or cand.id[:8]}.",
                    )

        return False, None, None

duplicate_detector = DuplicateDetector()

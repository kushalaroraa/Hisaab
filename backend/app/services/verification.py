from typing import Dict, Any, List

LINE_ITEM_DISPLAY_ROUNDING_TOLERANCE = 0.10
SUBTOTAL_DISPLAY_ROUNDING_TOLERANCE = 0.10
GRAND_TOTAL_ROUNDING_TOLERANCE = 0.50
STRICT_TOLERANCE = 0.05


class VerificationEngine:
    """
    Independent mathematical check and inconsistency detection engine.
    Accounts for displayed POS rounding tolerances while rigorously flagging
    genuine arithmetic and GST discrepancies.
    """

    def verify_invoice(self, data: Dict[str, Any]) -> Dict[str, Any]:
        issues: List[Dict[str, Any]] = []
        suggestions: List[Dict[str, Any]] = []
        has_math_discrepancy = False
        is_incomplete = False

        # 1. OCR Failure, Uncertainty & Mandatory Field Checks
        if data.get("extraction_status") == "OCR_FAILED":
            is_incomplete = True
            issues.append({
                "severity": "ERROR",
                "issue_type": "OCR_EXTRACTION_FAILED",
                "field_name": None,
                "message": "Automated OCR extraction failed on this document. Manual data entry and review required.",
            })

        for uncertain in data.get("uncertain_fields", []) or []:
            issues.append({
                "severity": "INFO",
                "issue_type": "LOW_CONFIDENCE_FIELD",
                "field_name": uncertain.get("field_name"),
                "line_item_index": uncertain.get("line_item_index"),
                "message": uncertain.get("message", "Field extracted with low OCR confidence; please review."),
                "extracted_value": uncertain.get("extracted_value"),
            })

        if not data.get("invoice_number"):
            is_incomplete = True
            issues.append({
                "severity": "ERROR",
                "issue_type": "MISSING_FIELD",
                "field_name": "invoice_number",
                "message": 'Mandatory field "Invoice Number" could not be detected from the document.',
            })

        if not data.get("invoice_date"):
            is_incomplete = True
            issues.append({
                "severity": "WARNING",
                "issue_type": "MISSING_FIELD",
                "field_name": "invoice_date",
                "message": "Invoice Date was not identified in the document.",
            })

        if not data.get("vendor_name"):
            is_incomplete = True
            issues.append({
                "severity": "WARNING",
                "issue_type": "MISSING_FIELD",
                "field_name": "vendor_name",
                "message": "Vendor / Supplier business name is missing.",
            })

        # 2. Line Items Mathematical Consistency (with <= ₹0.10 POS display rounding tolerance)
        line_items = data.get("line_items", []) or []
        calculated_items_sum = 0.0
        calculated_unrounded_sum = 0.0

        for idx, item in enumerate(line_items):
            qty = float(item.get("quantity") or 0.0)
            rate = float(item.get("unit_price") or 0.0)
            discount = float(item.get("discount") or 0.0)
            line_total = float(item.get("line_total") or 0.0)

            expected_line_total = max(0.0, (qty * rate) - discount)
            calculated_items_sum += line_total
            calculated_unrounded_sum += expected_line_total

            diff = abs(expected_line_total - line_total)
            if diff > LINE_ITEM_DISPLAY_ROUNDING_TOLERANCE:
                has_math_discrepancy = True
                issues.append({
                    "severity": "WARNING",
                    "issue_type": "CALCULATION_MISMATCH",
                    "field_name": "line_items",
                    "line_item_index": idx,
                    "message": (
                        f'Line item "{item.get("item_name")}" total ₹{line_total:.2f} '
                        f'differs from calculated Qty × Rate (₹{expected_line_total:.2f}).'
                    ),
                    "extracted_value": f"₹{line_total:.2f}",
                    "expected_value": f"₹{expected_line_total:.2f}",
                })
            elif diff > STRICT_TOLERANCE:
                issues.append({
                    "severity": "INFO",
                    "issue_type": "DISPLAY_ROUNDING",
                    "field_name": "line_items",
                    "line_item_index": idx,
                    "message": (
                        f'Line item "{item.get("item_name")}" displayed total ₹{line_total:.2f} '
                        f'reflects POS display rounding from ₹{expected_line_total:.2f} (diff ₹{diff:.2f} ≤ ₹0.10).'
                    ),
                    "extracted_value": f"₹{line_total:.2f}",
                    "expected_value": f"₹{expected_line_total:.2f}",
                })

        # 3. Sum of Line Items vs Subtotal
        subtotal = float(data.get("subtotal") or 0.0)
        if len(line_items) > 0:
            sub_diff_displayed = abs(calculated_items_sum - subtotal)
            sub_diff_unrounded = abs(calculated_unrounded_sum - subtotal)
            best_sub_diff = min(sub_diff_displayed, sub_diff_unrounded)
            if best_sub_diff > SUBTOTAL_DISPLAY_ROUNDING_TOLERANCE:
                has_math_discrepancy = True
                issues.append({
                    "severity": "WARNING",
                    "issue_type": "CALCULATION_MISMATCH",
                    "field_name": "subtotal",
                    "message": (
                        f"Sum of extracted line items (₹{calculated_items_sum:.2f}) "
                        f"does not match invoice Subtotal (₹{subtotal:.2f})."
                    ),
                    "extracted_value": f"₹{subtotal:.2f}",
                    "expected_value": f"₹{calculated_items_sum:.2f}",
                })
                suggestions.append({
                    "field_name": "subtotal",
                    "suggested_value": round(calculated_items_sum, 2),
                    "formatted_value": f"₹{calculated_items_sum:.2f}",
                    "reason": f"Update subtotal to sum of items ({calculated_items_sum:.2f})",
                })
            elif sub_diff_displayed > STRICT_TOLERANCE and sub_diff_unrounded <= STRICT_TOLERANCE:
                issues.append({
                    "severity": "INFO",
                    "issue_type": "DISPLAY_ROUNDING",
                    "field_name": "subtotal",
                    "message": (
                        f"Invoice subtotal (₹{subtotal:.2f}) matches unrounded line-item sum "
                        f"(₹{calculated_unrounded_sum:.2f}) with displayed line rounding."
                    ),
                    "extracted_value": f"₹{subtotal:.2f}",
                    "expected_value": f"₹{calculated_unrounded_sum:.2f}",
                })

        # 4. GST Intra-State Consistency (CGST must equal SGST)
        cgst = float(data.get("cgst_amount") or 0.0)
        sgst = float(data.get("sgst_amount") or 0.0)
        igst = float(data.get("igst_amount") or 0.0)

        if (cgst > 0 or sgst > 0) and abs(cgst - sgst) > STRICT_TOLERANCE:
            has_math_discrepancy = True
            issues.append({
                "severity": "ERROR",
                "issue_type": "GST_INCONSISTENCY",
                "field_name": "sgst_amount",
                "message": (
                    f"Intra-state supply CGST (₹{cgst:.2f}) does not match SGST (₹{sgst:.2f}). "
                    "In standard GST, CGST and SGST rates are identical."
                ),
                "extracted_value": f"₹{sgst:.2f}",
                "expected_value": f"₹{cgst:.2f}",
            })
            suggestions.append({
                "field_name": "sgst_amount",
                "suggested_value": round(cgst, 2),
                "formatted_value": f"₹{cgst:.2f}",
                "reason": f"Align SGST with CGST (₹{cgst:.2f})",
            })

        # 5. Grand Total Verification (<= ₹0.50 tolerance ONLY when no explicit round_off is present)
        discount = float(data.get("discount_amount") or 0.0)
        taxable_raw = data.get("taxable_amount")
        taxable = float(taxable_raw) if (taxable_raw is not None and float(taxable_raw) > 0) else max(0.0, subtotal - discount)
        other = float(data.get("other_charges") or 0.0)
        round_off = float(data.get("round_off") or 0.0)
        grand_total = float(data.get("grand_total") or 0.0)

        calculated_grand_total = taxable + cgst + sgst + igst + other + round_off
        has_explicit_round_off = abs(round_off) >= 1e-6

        if grand_total > 0:
            gt_diff = abs(calculated_grand_total - grand_total)
            allowed_gt_tol = STRICT_TOLERANCE if has_explicit_round_off else GRAND_TOTAL_ROUNDING_TOLERANCE

            if gt_diff > allowed_gt_tol:
                has_math_discrepancy = True
                issues.append({
                    "severity": "WARNING",
                    "issue_type": "CALCULATION_MISMATCH",
                    "field_name": "grand_total",
                    "message": (
                        f"Grand total ₹{grand_total:.2f} differs from calculated sum of "
                        f"taxable value + taxes (₹{calculated_grand_total:.2f})."
                    ),
                    "extracted_value": f"₹{grand_total:.2f}",
                    "expected_value": f"₹{calculated_grand_total:.2f}",
                })
                suggestions.append({
                    "field_name": "grand_total",
                    "suggested_value": round(calculated_grand_total, 2),
                    "formatted_value": f"₹{calculated_grand_total:.2f}",
                    "reason": f"Adjust grand total to calculated sum (₹{calculated_grand_total:.2f})",
                })
            elif not has_explicit_round_off and gt_diff > STRICT_TOLERANCE:
                issues.append({
                    "severity": "INFO",
                    "issue_type": "DISPLAY_ROUNDING",
                    "field_name": "grand_total",
                    "message": (
                        f"Grand total ₹{grand_total:.2f} includes implicit POS rounding of "
                        f"₹{grand_total - calculated_grand_total:+.2f} from ₹{calculated_grand_total:.2f}."
                    ),
                    "extracted_value": f"₹{grand_total:.2f}",
                    "expected_value": f"₹{calculated_grand_total:.2f}",
                })

        # Assign calculation status
        if has_math_discrepancy:
            status = "MATH_DISCREPANCY"
        elif is_incomplete:
            status = "INCOMPLETE_DATA"
        else:
            status = "MATH_CONSISTENT"

        return {
            "calculation_status": status,
            "issues": issues,
            "calculated_grand_total": round(calculated_grand_total, 2),
            "suggestions": suggestions,
            "has_discrepancy": has_math_discrepancy,
        }


verification_engine = VerificationEngine()

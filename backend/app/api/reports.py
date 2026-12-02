import csv
import io
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import openpyxl
from dateutil import parser as dateutil_parser
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.invoice import Invoice
from app.models.user import User

router = APIRouter(prefix="/reports", tags=["Reports & Analytics"])


def _parse_invoice_date(raw_date: Optional[str], fallback: Optional[datetime] = None) -> Optional[datetime]:
    """Parses ISO (YYYY-MM-DD) or regional (DD/MM/YYYY, DD/MM/YY, DD-MMM-YYYY) invoice dates."""
    if raw_date:
        text = str(raw_date).strip()
        if text:
            # Prefer ISO YYYY-MM-DD directly first
            for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y"):
                try:
                    return datetime.strptime(text[:10], fmt)
                except ValueError:
                    pass
            try:
                return dateutil_parser.parse(text, dayfirst=True)
            except Exception:
                pass
    return fallback


def _filter_invoices_by_date_range(invoices: List[Invoice], date_range: str) -> List[Invoice]:
    """Filters invoices cleanly regardless of raw date string format."""
    if not date_range or date_range == "all":
        return invoices

    now = datetime.now(timezone.utc)
    filtered: List[Invoice] = []

    if date_range == "current_month":
        for inv in invoices:
            dt = _parse_invoice_date(inv.invoice_date, inv.created_at)
            if dt and dt.year == now.year and dt.month == now.month:
                filtered.append(inv)
        return filtered

    if date_range == "current_quarter":
        m = now.month
        if m in (1, 2, 3):
            q_months = {1, 2, 3}
        elif m in (4, 5, 6):
            q_months = {4, 5, 6}
        elif m in (7, 8, 9):
            q_months = {7, 8, 9}
        else:
            q_months = {10, 11, 12}
        for inv in invoices:
            dt = _parse_invoice_date(inv.invoice_date, inv.created_at)
            if dt and dt.year == now.year and dt.month in q_months:
                filtered.append(inv)
        return filtered

    if date_range == "current_fy":
        fy_year = now.year if now.month >= 4 else now.year - 1
        fy_start = datetime(fy_year, 4, 1)
        fy_end = datetime(fy_year + 1, 3, 31, 23, 59, 59)
        for inv in invoices:
            dt = _parse_invoice_date(inv.invoice_date, inv.created_at)
            if dt:
                dt_naive = dt.replace(tzinfo=None)
                if fy_start <= dt_naive <= fy_end:
                    filtered.append(inv)
        return filtered

    return invoices


@router.get("/summary")
def get_reports_summary(
    date_range: str = Query("all", description="all, current_month, current_quarter, current_fy"),
    include_demo: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Balanced financial & management summary driven by live PostgreSQL/SQLite records:
    total spend, invoices, monthly spending, vendor-wise spending, status counts, and GST breakdown.
    """
    query = db.query(Invoice).filter(Invoice.user_id == current_user.id)
    if not include_demo:
        query = query.filter(Invoice.is_demo == False)

    all_invoices: List[Invoice] = query.order_by(desc(Invoice.created_at)).all()
    invoices = _filter_invoices_by_date_range(all_invoices, date_range)

    total_invoices = len(invoices)
    total_spend = round(sum(float(inv.grand_total or 0.0) for inv in invoices), 2)
    avg_invoice_value = round((total_spend / total_invoices), 2) if total_invoices > 0 else 0.0

    # Vendor spending analysis
    vendor_agg: Dict[str, Dict[str, Any]] = {}
    for inv in invoices:
        v_name = inv.vendor_name or "Unnamed Vendor"
        if v_name not in vendor_agg:
            vendor_agg[v_name] = {"vendor_name": v_name, "spend": 0.0, "invoice_count": 0}
        vendor_agg[v_name]["spend"] = round(vendor_agg[v_name]["spend"] + float(inv.grand_total or 0.0), 2)
        vendor_agg[v_name]["invoice_count"] += 1

    top_vendors = sorted(vendor_agg.values(), key=lambda x: x["spend"], reverse=True)[:8]

    # Monthly spending analysis (chronological YYYY-MM)
    month_agg: Dict[str, Dict[str, Any]] = {}
    for inv in invoices:
        dt = _parse_invoice_date(inv.invoice_date, inv.created_at)
        if not dt:
            continue
        month_key = dt.strftime("%Y-%m")
        month_label = dt.strftime("%b %Y")
        if month_key not in month_agg:
            month_agg[month_key] = {"month": month_key, "label": month_label, "spend": 0.0, "invoice_count": 0}
        month_agg[month_key]["spend"] = round(month_agg[month_key]["spend"] + float(inv.grand_total or 0.0), 2)
        month_agg[month_key]["invoice_count"] += 1

    monthly_spending = [month_agg[k] for k in sorted(month_agg.keys())]

    # Independent status distribution
    status_distribution = {
        "consistent": sum(1 for inv in invoices if inv.calculation_status == "MATH_CONSISTENT"),
        "discrepancy": sum(1 for inv in invoices if inv.calculation_status == "MATH_DISCREPANCY"),
        "incomplete": sum(1 for inv in invoices if inv.calculation_status == "INCOMPLETE_DATA"),
        "pending_review": sum(1 for inv in invoices if inv.review_status == "PENDING_REVIEW"),
        "verified": sum(1 for inv in invoices if inv.review_status == "HUMAN_CONFIRMED"),
    }

    # Tax breakdown
    cgst_total = round(sum(float(inv.cgst_amount or 0.0) for inv in invoices), 2)
    sgst_total = round(sum(float(inv.sgst_amount or 0.0) for inv in invoices), 2)
    igst_total = round(sum(float(inv.igst_amount or 0.0) for inv in invoices), 2)
    taxable_base = round(
        sum(
            float(inv.taxable_amount)
            if (inv.taxable_amount is not None and float(inv.taxable_amount) > 0)
            else float(inv.subtotal or 0.0)
            for inv in invoices
        ),
        2,
    )
    total_tax = round(cgst_total + sgst_total + igst_total, 2)

    return {
        "total_spend": total_spend,
        "total_invoices": total_invoices,
        "avg_invoice_value": avg_invoice_value,
        "top_vendors": top_vendors,
        "monthly_spending": monthly_spending,
        "status_distribution": status_distribution,
        "tax_breakdown": {
            "taxable_base": taxable_base,
            "cgst": cgst_total,
            "sgst": sgst_total,
            "igst": igst_total,
            "total_tax": total_tax,
        },
    }


@router.get("/tax-summary")
def get_tax_summary(
    include_demo: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns database-driven tax aggregate rows for preview table."""
    query = db.query(Invoice).filter(Invoice.user_id == current_user.id)
    if not include_demo:
        query = query.filter(Invoice.is_demo == False)

    invoices = query.all()
    cgst_tax = round(sum(float(inv.cgst_amount or 0.0) for inv in invoices), 2)
    sgst_tax = round(sum(float(inv.sgst_amount or 0.0) for inv in invoices), 2)
    igst_tax = round(sum(float(inv.igst_amount or 0.0) for inv in invoices), 2)

    cgst_base = round(
        sum(
            float(inv.taxable_amount or inv.subtotal or 0.0)
            for inv in invoices
            if (inv.cgst_amount or 0) > 0
        ),
        2,
    )
    sgst_base = round(
        sum(
            float(inv.taxable_amount or inv.subtotal or 0.0)
            for inv in invoices
            if (inv.sgst_amount or 0) > 0
        ),
        2,
    )
    igst_base = round(
        sum(
            float(inv.taxable_amount or inv.subtotal or 0.0)
            for inv in invoices
            if (inv.igst_amount or 0) > 0
        ),
        2,
    )

    total_tax = round(cgst_tax + sgst_tax + igst_tax, 2)

    return {
        "cgst": {"rate": "Variable", "base": cgst_base, "tax": cgst_tax},
        "sgst": {"rate": "Variable", "base": sgst_base, "tax": sgst_tax},
        "igst": {"rate": "Variable", "base": igst_base, "tax": igst_tax},
        "total_tax": total_tax,
    }


@router.get("/export")
def export_invoices(
    format: str = Query("csv", description="csv or xlsx"),
    report_type: str = Query("ALL_INVOICES", description="ALL_INVOICES, GST_SUMMARY, VENDOR_SPEND"),
    date_range: str = Query("all", description="all, current_month, current_quarter, current_fy"),
    include_demo: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Live database-backed CSV and Excel (.xlsx via openpyxl) export.
    Outputs structured files with UTF-8 BOM encoding for CSV and styled sheets for Excel.
    """
    query = db.query(Invoice).filter(Invoice.user_id == current_user.id)
    if not include_demo:
        query = query.filter(Invoice.is_demo == False)

    all_invoices: List[Invoice] = query.order_by(desc(Invoice.invoice_date), desc(Invoice.created_at)).all()
    invoices = _filter_invoices_by_date_range(all_invoices, date_range)

    filename_ts = datetime.now().strftime("%Y%m%d_%H%M%S")

    if format.lower() == "csv":
        output = io.StringIO()
        output.write("\ufeff")
        writer = csv.writer(output)

        if report_type == "GST_SUMMARY":
            writer.writerow([
                "Invoice Number", "Date", "Vendor Name", "Vendor GSTIN",
                "Taxable Base (INR)", "CGST (INR)", "SGST (INR)", "IGST (INR)",
                "Total Tax (INR)", "Grand Total (INR)", "Calculation Status", "Review Status",
            ])
            for inv in invoices:
                cgst = float(inv.cgst_amount or 0.0)
                sgst = float(inv.sgst_amount or 0.0)
                igst = float(inv.igst_amount or 0.0)
                writer.writerow([
                    inv.invoice_number or "",
                    inv.invoice_date or "",
                    inv.vendor_name or "",
                    inv.vendor_gstin or "",
                    f"{float(inv.taxable_amount or inv.subtotal or 0.0):.2f}",
                    f"{cgst:.2f}",
                    f"{sgst:.2f}",
                    f"{igst:.2f}",
                    f"{cgst + sgst + igst:.2f}",
                    f"{float(inv.grand_total or 0.0):.2f}",
                    inv.calculation_status or "",
                    inv.review_status or "",
                ])
        elif report_type == "VENDOR_SPEND":
            writer.writerow(["Vendor Name", "Vendor GSTIN", "Invoices Count", "Total Spend (INR)", "Total Tax Paid (INR)"])
            vendor_map: Dict[str, Dict[str, Any]] = {}
            for inv in invoices:
                v = inv.vendor_name or "Unnamed Vendor"
                if v not in vendor_map:
                    vendor_map[v] = {
                        "name": v,
                        "gstin": inv.vendor_gstin or "",
                        "count": 0,
                        "spend": 0.0,
                        "tax": 0.0,
                    }
                vendor_map[v]["count"] += 1
                vendor_map[v]["spend"] += float(inv.grand_total or 0.0)
                vendor_map[v]["tax"] += float(inv.cgst_amount or 0.0) + float(inv.sgst_amount or 0.0) + float(inv.igst_amount or 0.0)

            for vdata in sorted(vendor_map.values(), key=lambda x: x["spend"], reverse=True):
                writer.writerow([
                    vdata["name"],
                    vdata["gstin"],
                    vdata["count"],
                    f"{vdata['spend']:.2f}",
                    f"{vdata['tax']:.2f}",
                ])
        else:
            writer.writerow([
                "Invoice Number", "Date", "Vendor Name", "Vendor GSTIN",
                "Subtotal (INR)", "Discount (INR)", "Taxable Value (INR)",
                "CGST (INR)", "SGST (INR)", "IGST (INR)", "Grand Total (INR)",
                "Calculation Status", "Review Status", "Is Duplicate", "Is Demo",
            ])
            for inv in invoices:
                writer.writerow([
                    inv.invoice_number or "",
                    inv.invoice_date or "",
                    inv.vendor_name or "",
                    inv.vendor_gstin or "",
                    f"{float(inv.subtotal or 0.0):.2f}",
                    f"{float(inv.discount_amount or 0.0):.2f}",
                    f"{float(inv.taxable_amount or 0.0):.2f}",
                    f"{float(inv.cgst_amount or 0.0):.2f}",
                    f"{float(inv.sgst_amount or 0.0):.2f}",
                    f"{float(inv.igst_amount or 0.0):.2f}",
                    f"{float(inv.grand_total or 0.0):.2f}",
                    inv.calculation_status or "",
                    inv.review_status or "",
                    "Yes" if inv.is_duplicate else "No",
                    "Yes" if inv.is_demo else "No",
                ])

        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue().encode("utf-8")]),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f"attachment; filename=HISAB_{report_type}_{filename_ts}.csv"},
        )

    # EXCEL (.xlsx) EXPORT VIA OPENPYXL
    wb = openpyxl.Workbook()
    ws_invoices = wb.active
    ws_invoices.title = "Invoices Summary"

    header_fill = PatternFill(start_color="059669", end_color="059669", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    regular_font = Font(name="Calibri", size=10)
    center_align = Alignment(horizontal="center", vertical="center")
    right_align = Alignment(horizontal="right", vertical="center")
    thin_border = Border(
        left=Side(style="thin", color="E2E8F0"),
        right=Side(style="thin", color="E2E8F0"),
        top=Side(style="thin", color="E2E8F0"),
        bottom=Side(style="thin", color="E2E8F0"),
    )

    headers = [
        "Invoice #", "Date", "Vendor Name", "Vendor GSTIN",
        "Subtotal (₹)", "Discount (₹)", "Taxable Value (₹)",
        "CGST (₹)", "SGST (₹)", "IGST (₹)", "Grand Total (₹)",
        "Calculations", "Verification Status",
    ]

    ws_invoices.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws_invoices.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_align

    for row_idx, inv in enumerate(invoices, start=2):
        ws_invoices.append([
            inv.invoice_number or "",
            inv.invoice_date or "",
            inv.vendor_name or "Unnamed Vendor",
            inv.vendor_gstin or "",
            float(inv.subtotal or 0.0),
            float(inv.discount_amount or 0.0),
            float(inv.taxable_amount or 0.0),
            float(inv.cgst_amount or 0.0),
            float(inv.sgst_amount or 0.0),
            float(inv.igst_amount or 0.0),
            float(inv.grand_total or 0.0),
            inv.calculation_status or "",
            inv.review_status or "",
        ])
        for col_idx in range(1, len(headers) + 1):
            c = ws_invoices.cell(row=row_idx, column=col_idx)
            c.font = regular_font
            c.border = thin_border
            if col_idx in [5, 6, 7, 8, 9, 10, 11]:
                c.number_format = "₹#,##0.00"
                c.alignment = right_align

    for col in ws_invoices.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        col_letter = get_column_letter(col[0].column)
        ws_invoices.column_dimensions[col_letter].width = max(max_len + 3, 12)

    ws_items = wb.create_sheet(title="Itemized Line Items")
    item_headers = ["Invoice #", "Item Description", "HSN Code", "Qty", "Unit Price (₹)", "Discount (₹)", "Tax Rate (%)", "Line Total (₹)"]
    ws_items.append(item_headers)
    for col_idx in range(1, len(item_headers) + 1):
        cell = ws_items.cell(row=1, column=col_idx)
        cell.fill = PatternFill(start_color="047857", end_color="047857", fill_type="solid")
        cell.font = header_font
        cell.alignment = center_align

    current_item_row = 2
    for inv in invoices:
        for it in (inv.line_items or []):
            ws_items.append([
                inv.invoice_number or inv.id[:8],
                it.item_name,
                it.hsn_code or "",
                float(it.quantity or 1.0),
                float(it.unit_price or 0.0),
                float(it.discount or 0.0),
                float(it.tax_rate or 18.0),
                float(it.line_total or 0.0),
            ])
            for col_idx in range(1, len(item_headers) + 1):
                c = ws_items.cell(row=current_item_row, column=col_idx)
                c.font = regular_font
                c.border = thin_border
                if col_idx in [4, 5, 6, 7, 8]:
                    c.alignment = right_align
                    if col_idx in [5, 6, 8]:
                        c.number_format = "₹#,##0.00"
            current_item_row += 1

    for col in ws_items.columns:
        max_len = max(len(str(cell.value or "")) for cell in col)
        col_letter = get_column_letter(col[0].column)
        ws_items.column_dimensions[col_letter].width = max(max_len + 3, 12)

    file_stream = io.BytesIO()
    wb.save(file_stream)
    file_stream.seek(0)

    return StreamingResponse(
        file_stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=HISAB_{report_type}_{filename_ts}.xlsx"},
    )

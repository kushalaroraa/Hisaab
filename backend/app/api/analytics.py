from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.api.deps import get_db, get_current_user
from app.models.user import User
from app.models.invoice import Invoice
from app.services.demo_data import seed_demo_invoices, clear_demo_invoices

router = APIRouter(prefix="/analytics", tags=["Analytics & Reports"])

@router.get("/stats")
def get_dashboard_stats(
    include_demo: bool = Query(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Invoice).filter(Invoice.user_id == current_user.id)
    if not include_demo:
        query = query.filter(Invoice.is_demo == False)

    invoices = query.all()

    total_invoices = len(invoices)
    total_expenditure = sum(float(inv.grand_total or 0.0) for inv in invoices)
    total_gst_paid = sum(
        float(inv.cgst_amount or 0.0) + float(inv.sgst_amount or 0.0) + float(inv.igst_amount or 0.0)
        for inv in invoices
    )
    pending_review_count = sum(1 for inv in invoices if inv.review_status == "PENDING_REVIEW")
    math_discrepancy_count = sum(1 for inv in invoices if inv.calculation_status == "MATH_DISCREPANCY")
    verified_count = sum(1 for inv in invoices if inv.review_status == "HUMAN_CONFIRMED")
    demo_invoices_count = sum(1 for inv in invoices if inv.is_demo)

    return {
        "total_invoices": total_invoices,
        "total_expenditure": total_expenditure,
        "total_gst_paid": total_gst_paid,
        "pending_review_count": pending_review_count,
        "math_discrepancy_count": math_discrepancy_count,
        "verified_count": verified_count,
        "demo_invoices_count": demo_invoices_count,
    }

@router.post("/seed-demo-data")
def seed_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    created = seed_demo_invoices(db, current_user.id)
    return {"message": f"Successfully created {created} demo invoices for testing.", "created_count": created}

@router.post("/clear-demo-data")
def clear_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = clear_demo_invoices(db, current_user.id)
    return {"message": f"Removed {deleted} demo invoices.", "deleted_count": deleted}

import csv
import io
from datetime import date, timedelta
from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_admin
from app.core.database import get_db
from app.models.models import Customer, Installment, InstallmentFine, Loan, PaymentTransaction, User
from app.services.financial import compute_loan_summary, money
from app.services.pdf_service import generate_report_pdf

router = APIRouter(prefix="/reports", tags=["Reports"])

ReportType = Literal[
    "daily_collection",
    "weekly_collection",
    "monthly_collection",
    "customer_loans",
    "customer_payments",
    "overdue_installments",
    "fine_collection",
    "outstanding_balance",
    "completed_loans",
]


def _build_report_data(
    db: Session,
    report_type: ReportType,
    from_date: Optional[date],
    to_date: Optional[date],
    customer_id: Optional[int],
) -> tuple[str, list[str], list[list[str]], dict]:
    today = date.today()
    customers = {c.id: c for c in db.query(Customer).all()}

    if report_type in ("daily_collection", "weekly_collection", "monthly_collection"):
        if not from_date:
            if report_type == "daily_collection":
                from_date = today
            elif report_type == "weekly_collection":
                from_date = today - timedelta(days=6)
            else:
                from_date = today.replace(day=1)
        if not to_date:
            to_date = today

        q = (
            db.query(PaymentTransaction)
            .options(joinedload(PaymentTransaction.loan))
            .filter(PaymentTransaction.payment_date >= from_date, PaymentTransaction.payment_date <= to_date)
        )
        if customer_id:
            q = q.filter(PaymentTransaction.customer_id == customer_id)
        txns = q.order_by(PaymentTransaction.payment_date.desc(), PaymentTransaction.id.desc()).all()

        headers = ["Receipt", "Date", "Customer", "Loan Ref", "Type", "Method", "Principal", "Fine", "Total"]
        rows = [
            [
                t.receipt_number,
                t.payment_date.isoformat(),
                customers[t.customer_id].full_name if t.customer_id in customers else "",
                t.loan.loan_reference if t.loan else "",
                t.entry_type,
                t.payment_method,
                str(money(t.principal_allocated)),
                str(money(t.fine_allocated)),
                str(money(t.amount)),
            ]
            for t in txns
        ]
        total_amt = money(sum((money(t.amount) for t in txns), Decimal("0.00")))
        title = report_type.replace("_", " ").title() + " Report"
        return title, headers, rows, {"count": len(rows), "total_amount": str(total_amt), "from_date": from_date.isoformat(), "to_date": to_date.isoformat()}

    if report_type == "customer_loans":
        q = db.query(Loan).options(joinedload(Loan.customer), joinedload(Loan.installments), joinedload(Loan.fines))
        if customer_id:
            q = q.filter(Loan.customer_id == customer_id)
        if from_date:
            q = q.filter(Loan.start_date >= from_date)
        if to_date:
            q = q.filter(Loan.start_date <= to_date)
        loans = q.order_by(Loan.created_at.desc()).all()
        headers = ["Loan Ref", "Customer", "Mobile", "Start Date", "Frequency", "Original Amt", "Principal Paid", "Principal Out", "Fine Out", "Total Out", "Status"]
        rows = []
        total_out = Decimal("0.00")
        for l in loans:
            s = compute_loan_summary(l)
            total_out = money(total_out + s.total_outstanding)
            rows.append([
                l.loan_reference,
                l.customer.full_name if l.customer else "",
                l.customer.mobile_number if l.customer else "",
                l.start_date.isoformat(),
                l.frequency,
                str(s.original_amount),
                str(s.total_principal_paid),
                str(s.principal_outstanding),
                str(s.fine_outstanding),
                str(s.total_outstanding),
                l.status,
            ])
        return "Customer-wise Loan Report", headers, rows, {"count": len(rows), "total_outstanding": str(total_out)}

    if report_type == "customer_payments":
        q = db.query(PaymentTransaction).options(joinedload(PaymentTransaction.loan))
        if customer_id:
            q = q.filter(PaymentTransaction.customer_id == customer_id)
        if from_date:
            q = q.filter(PaymentTransaction.payment_date >= from_date)
        if to_date:
            q = q.filter(PaymentTransaction.payment_date <= to_date)
        txns = q.order_by(PaymentTransaction.payment_date.desc()).all()
        headers = ["Receipt", "Customer", "Loan Ref", "Date", "Method", "Principal", "Fine", "Amount", "Reference"]
        rows = [
            [
                t.receipt_number,
                customers[t.customer_id].full_name if t.customer_id in customers else "",
                t.loan.loan_reference if t.loan else "",
                t.payment_date.isoformat(),
                t.payment_method,
                str(money(t.principal_allocated)),
                str(money(t.fine_allocated)),
                str(money(t.amount)),
                t.transaction_reference or "",
            ]
            for t in txns
        ]
        total_amt = money(sum((money(t.amount) for t in txns), Decimal("0.00")))
        return "Customer-wise Payment Report", headers, rows, {"count": len(rows), "total_amount": str(total_amt)}

    if report_type == "overdue_installments":
        q = (
            db.query(Installment)
            .options(joinedload(Installment.fine), joinedload(Installment.loan).joinedload(Loan.customer))
            .filter(Installment.is_current_schedule.is_(True), Installment.status.in_(["overdue", "missed"]))
        )
        if from_date:
            q = q.filter(Installment.due_date >= from_date)
        if to_date:
            q = q.filter(Installment.due_date <= to_date)
        insts = q.order_by(Installment.due_date.asc()).all()
        if customer_id:
            insts = [i for i in insts if i.loan and i.loan.customer_id == customer_id]
        headers = ["Loan Ref", "Customer", "Inst #", "Due Date", "Scheduled", "Paid", "Remaining", "Fine", "Status"]
        rows = []
        total_rem = Decimal("0.00")
        for i in insts:
            rem = max(Decimal("0.00"), money(i.scheduled_amount) - money(i.principal_paid))
            total_rem = money(total_rem + rem)
            rows.append([
                i.loan.loan_reference if i.loan else "",
                i.loan.customer.full_name if (i.loan and i.loan.customer) else "",
                str(i.installment_number),
                i.due_date.isoformat(),
                str(money(i.scheduled_amount)),
                str(money(i.principal_paid)),
                str(rem),
                str(money(i.fine.fine_amount)) if i.fine else "0.00",
                i.status,
            ])
        return "Overdue Installment Report", headers, rows, {"count": len(rows), "total_overdue_principal": str(total_rem)}

    if report_type == "fine_collection":
        q = db.query(InstallmentFine).options(joinedload(InstallmentFine.loan), joinedload(InstallmentFine.installment))
        if customer_id:
            q = q.filter(InstallmentFine.customer_id == customer_id)
        fines = q.order_by(InstallmentFine.applied_at.desc()).all()
        headers = ["Loan Ref", "Customer", "Inst #", "Fine Amount", "Paid", "Waived", "Outstanding", "Status", "Reason"]
        rows = []
        total_paid = Decimal("0.00")
        total_out = Decimal("0.00")
        for f in fines:
            out = max(Decimal("0.00"), money(money(f.fine_amount) - money(f.paid_amount) - money(f.waived_amount)))
            total_paid = money(total_paid + money(f.paid_amount))
            total_out = money(total_out + out)
            rows.append([
                f.loan.loan_reference if f.loan else "",
                customers[f.customer_id].full_name if f.customer_id in customers else "",
                str(f.installment.installment_number) if f.installment else "",
                str(money(f.fine_amount)),
                str(money(f.paid_amount)),
                str(money(f.waived_amount)),
                str(out),
                f.status,
                f.applied_reason,
            ])
        return "Fine Collection Report", headers, rows, {"count": len(rows), "total_fines_paid": str(total_paid), "total_fines_outstanding": str(total_out)}

    if report_type == "outstanding_balance":
        q = db.query(Loan).options(joinedload(Loan.customer), joinedload(Loan.installments), joinedload(Loan.fines)).filter(Loan.status.in_(["active", "overdue"]))
        if customer_id:
            q = q.filter(Loan.customer_id == customer_id)
        loans = q.all()
        headers = ["Loan Ref", "Customer", "Original Amt", "Principal Paid", "Principal Out", "Fine Out", "Total Out", "Status"]
        rows = []
        grand_total = Decimal("0.00")
        for l in loans:
            s = compute_loan_summary(l)
            grand_total = money(grand_total + s.total_outstanding)
            rows.append([
                l.loan_reference,
                l.customer.full_name if l.customer else "",
                str(s.original_amount),
                str(s.total_principal_paid),
                str(s.principal_outstanding),
                str(s.fine_outstanding),
                str(s.total_outstanding),
                l.status,
            ])
        return "Outstanding Balance Report", headers, rows, {"count": len(rows), "grand_total_outstanding": str(grand_total)}

    # completed_loans
    q = db.query(Loan).options(joinedload(Loan.customer), joinedload(Loan.installments), joinedload(Loan.fines)).filter(Loan.status == "completed")
    if customer_id:
        q = q.filter(Loan.customer_id == customer_id)
    loans = q.all()
    headers = ["Loan Ref", "Customer", "Start Date", "Original Amt", "Principal Paid", "Fines Paid", "Total Collected", "Status"]
    rows = []
    for l in loans:
        s = compute_loan_summary(l)
        rows.append([
            l.loan_reference,
            l.customer.full_name if l.customer else "",
            l.start_date.isoformat(),
            str(s.original_amount),
            str(s.total_principal_paid),
            str(s.total_fines_paid),
            str(s.total_collected),
            l.status,
        ])
    return "Completed Loans Report", headers, rows, {"count": len(rows)}


@router.get("/{report_type}")
def get_report(
    report_type: ReportType,
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    customer_id: Optional[int] = Query(default=None),
    export: Optional[Literal["csv", "pdf"]] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    title, headers, rows, meta = _build_report_data(db, report_type, from_date, to_date, customer_id)

    if export == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(headers)
        writer.writerows(rows)
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{report_type}.csv"'},
        )

    if export == "pdf":
        subtitle = f"Records: {len(rows)}"
        if from_date or to_date:
            subtitle += f" | Date Range: {from_date or 'Start'} to {to_date or 'Today'}"
        pdf_bytes = generate_report_pdf(title, headers, rows, subtitle=subtitle)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{report_type}.pdf"'},
        )

    return {
        "title": title,
        "report_type": report_type,
        "headers": headers,
        "rows": rows,
        "meta": meta,
    }

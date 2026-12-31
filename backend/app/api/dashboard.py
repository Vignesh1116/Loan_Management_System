from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from dateutil.relativedelta import relativedelta
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.models.models import Customer, Installment, InstallmentFine, Loan, PaymentTransaction, User
from app.services.financial import compute_loan_summary, money, refresh_loan_statuses

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/admin")
def admin_dashboard(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    today = date.today()
    month_start = today.replace(day=1)

    customers = db.query(Customer).all()
    loans = (
        db.query(Loan)
        .options(joinedload(Loan.customer), joinedload(Loan.installments).joinedload(Installment.fine), joinedload(Loan.fines))
        .all()
    )
    txns = db.query(PaymentTransaction).order_by(PaymentTransaction.payment_date.desc(), PaymentTransaction.id.desc()).all()

    total_distributed = Decimal("0.00")
    total_principal_collected = Decimal("0.00")
    total_principal_outstanding = Decimal("0.00")
    total_fines_collected = Decimal("0.00")
    total_fines_outstanding = Decimal("0.00")
    overdue_installments_count = 0
    upcoming_emis_count = 0
    completed_loans_count = 0

    status_counts: dict[str, int] = defaultdict(int)
    customer_report_map: dict[int, dict] = {}
    upcoming_list: list[dict] = []
    overdue_list: list[dict] = []

    for loan in loans:
        if loan.status == "cancelled":
            status_counts["cancelled"] += 1
            continue
        summary = refresh_loan_statuses(db, loan, today)
        total_distributed = money(total_distributed + summary.original_amount)
        total_principal_collected = money(total_principal_collected + summary.total_principal_paid)
        total_principal_outstanding = money(total_principal_outstanding + summary.principal_outstanding)
        total_fines_collected = money(total_fines_collected + summary.total_fines_paid)
        total_fines_outstanding = money(total_fines_outstanding + summary.fine_outstanding)
        overdue_installments_count += summary.overdue_installments_count
        status_counts[loan.status] += 1
        if loan.status == "completed":
            completed_loans_count += 1

        c = loan.customer
        if c:
            entry = customer_report_map.setdefault(
                c.id,
                {
                    "customer_id": c.id,
                    "customer_name": c.full_name,
                    "total_loan": Decimal("0.00"),
                    "collected": Decimal("0.00"),
                    "outstanding": Decimal("0.00"),
                    "fines_outstanding": Decimal("0.00"),
                },
            )
            entry["total_loan"] = money(entry["total_loan"] + summary.original_amount)
            entry["collected"] = money(entry["collected"] + summary.total_principal_paid + summary.total_fines_paid)
            entry["outstanding"] = money(entry["outstanding"] + summary.principal_outstanding)
            entry["fines_outstanding"] = money(entry["fines_outstanding"] + summary.fine_outstanding)

        for inst in loan.installments:
            if not inst.is_current_schedule:
                continue
            rem = max(Decimal("0.00"), money(inst.scheduled_amount) - money(inst.principal_paid))
            if rem <= Decimal("0.00"):
                continue
            if inst.status in ("overdue", "missed"):
                overdue_list.append({
                    "installment_id": inst.id,
                    "loan_id": loan.id,
                    "loan_reference": loan.loan_reference,
                    "customer_name": c.full_name if c else "",
                    "installment_number": inst.installment_number,
                    "due_date": inst.due_date.isoformat(),
                    "remaining_amount": str(rem),
                    "fine_amount": str(money(inst.fine.fine_amount)) if inst.fine else "0.00",
                    "status": inst.status,
                })
            elif today <= inst.due_date <= today + timedelta(days=14):
                upcoming_emis_count += 1
                upcoming_list.append({
                    "installment_id": inst.id,
                    "loan_id": loan.id,
                    "loan_reference": loan.loan_reference,
                    "customer_name": c.full_name if c else "",
                    "installment_number": inst.installment_number,
                    "due_date": inst.due_date.isoformat(),
                    "remaining_amount": str(rem),
                    "status": inst.status,
                })

    db.commit()

    # Collections today and this month (net of reversals)
    todays_collections = money(
        sum((money(t.amount) for t in txns if t.payment_date == today), Decimal("0.00"))
    )
    month_collections = money(
        sum((money(t.amount) for t in txns if t.payment_date >= month_start), Decimal("0.00"))
    )

    # Monthly collection chart (last 6 months)
    monthly_series: list[dict] = []
    for i in range(5, -1, -1):
        m_start = (today.replace(day=1) - relativedelta(months=i))
        m_end = (m_start + relativedelta(months=1)) - timedelta(days=1)
        m_principal = money(
            sum((money(t.principal_allocated) for t in txns if m_start <= t.payment_date <= m_end), Decimal("0.00"))
        )
        m_fines = money(
            sum((money(t.fine_allocated) for t in txns if m_start <= t.payment_date <= m_end), Decimal("0.00"))
        )
        monthly_series.append({
            "month": m_start.strftime("%b %Y"),
            "principal": float(m_principal),
            "fines": float(m_fines),
            "total": float(money(m_principal + m_fines)),
        })

    # Payment status chart (installments)
    inst_status_counts: dict[str, int] = defaultdict(int)
    for loan in loans:
        if loan.status == "cancelled":
            continue
        for inst in loan.installments:
            if inst.is_current_schedule:
                inst_status_counts[inst.status] += 1

    # Recent transactions
    customer_names = {c.id: c.full_name for c in customers}
    loan_refs = {l.id: l.loan_reference for l in loans}
    recent_txns = [
        {
            "id": t.id,
            "receipt_number": t.receipt_number,
            "customer_name": customer_names.get(t.customer_id, ""),
            "loan_reference": loan_refs.get(t.loan_id, ""),
            "entry_type": t.entry_type,
            "payment_date": t.payment_date.isoformat(),
            "payment_method": t.payment_method,
            "amount": str(money(t.amount)),
            "principal_allocated": str(money(t.principal_allocated)),
            "fine_allocated": str(money(t.fine_allocated)),
            "is_reversed": t.is_reversed,
        }
        for t in txns[:10]
    ]

    # Customer-wise collection report
    customer_report = [
        {
            "customer_id": v["customer_id"],
            "customer_name": v["customer_name"],
            "total_loan": float(v["total_loan"]),
            "collected": float(v["collected"]),
            "outstanding": float(v["outstanding"]),
            "fines_outstanding": float(v["fines_outstanding"]),
        }
        for v in sorted(customer_report_map.values(), key=lambda x: x["total_loan"], reverse=True)[:10]
    ]

    # Outstanding balance chart (top loans / customers)
    balance_chart = [
        {
            "name": v["customer_name"][:16],
            "collected": float(v["collected"]),
            "outstanding": float(v["outstanding"]),
        }
        for v in sorted(customer_report_map.values(), key=lambda x: x["outstanding"], reverse=True)[:8]
    ]

    return {
        "kpis": {
            "total_customers": len(customers),
            "total_loans_distributed": str(total_distributed),
            "total_principal_collected": str(total_principal_collected),
            "total_principal_outstanding": str(total_principal_outstanding),
            "total_fines_collected": str(total_fines_collected),
            "total_fines_outstanding": str(total_fines_outstanding),
            "total_outstanding": str(money(total_principal_outstanding + total_fines_outstanding)),
            "todays_collections": str(todays_collections),
            "this_month_collections": str(month_collections),
            "overdue_installments": overdue_installments_count,
            "upcoming_emis": upcoming_emis_count,
            "completed_loans": completed_loans_count,
        },
        "charts": {
            "monthly_collections": monthly_series,
            "outstanding_balance": balance_chart,
            "payment_status": [
                {"name": k.replace("_", " ").title(), "value": v}
                for k, v in inst_status_counts.items()
            ],
            "loan_status": [
                {"name": k.replace("_", " ").title(), "value": v}
                for k, v in status_counts.items()
            ],
            "customer_collection_report": customer_report,
        },
        "overdue_list": sorted(overdue_list, key=lambda x: x["due_date"])[:10],
        "upcoming_list": sorted(upcoming_list, key=lambda x: x["due_date"])[:10],
        "recent_transactions": recent_txns,
    }


@router.get("/customer")
def customer_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role != "customer":
        return {"message": "Use /api/dashboard/admin for administrator metrics."}

    customer = db.query(Customer).filter(Customer.user_id == current_user.id).first()
    if not customer:
        return {"error": "Customer profile not found."}

    loans = (
        db.query(Loan)
        .options(joinedload(Loan.installments).joinedload(Installment.fine), joinedload(Loan.fines))
        .filter(Loan.customer_id == customer.id, Loan.status != "cancelled")
        .order_by(Loan.created_at.desc())
        .all()
    )

    total_loan = Decimal("0.00")
    total_paid = Decimal("0.00")
    principal_out = Decimal("0.00")
    fine_out = Decimal("0.00")
    next_due_date = None
    next_due_amount = None
    missed_items: list[dict] = []

    for loan in loans:
        summary = refresh_loan_statuses(db, loan)
        total_loan = money(total_loan + summary.original_amount)
        total_paid = money(total_paid + summary.total_principal_paid + summary.total_fines_paid)
        principal_out = money(principal_out + summary.principal_outstanding)
        fine_out = money(fine_out + summary.fine_outstanding)
        if summary.next_due_date and (next_due_date is None or summary.next_due_date < next_due_date):
            next_due_date = summary.next_due_date
            next_due_amount = summary.next_due_amount

        for inst in loan.installments:
            if not inst.is_current_schedule:
                continue
            rem = max(Decimal("0.00"), money(inst.scheduled_amount) - money(inst.principal_paid))
            if inst.status in ("overdue", "missed") and rem > Decimal("0.00"):
                missed_items.append({
                    "loan_reference": loan.loan_reference,
                    "installment_number": inst.installment_number,
                    "due_date": inst.due_date.isoformat(),
                    "scheduled_amount": str(money(inst.scheduled_amount)),
                    "remaining_amount": str(rem),
                    "fine_amount": str(money(inst.fine.fine_amount)) if inst.fine else "0.00",
                    "status": inst.status,
                })

    db.commit()

    recent_payments = (
        db.query(PaymentTransaction)
        .filter(PaymentTransaction.customer_id == customer.id)
        .order_by(PaymentTransaction.payment_date.desc(), PaymentTransaction.id.desc())
        .limit(10)
        .all()
    )
    loan_refs = {l.id: l.loan_reference for l in loans}

    return {
        "customer": {
            "id": customer.id,
            "customer_code": customer.customer_code,
            "full_name": customer.full_name,
            "mobile_number": customer.mobile_number,
            "email": customer.email,
        },
        "summary": {
            "original_loan_amount": str(total_loan),
            "total_paid_amount": str(total_paid),
            "principal_outstanding": str(principal_out),
            "outstanding_fines": str(fine_out),
            "total_outstanding_amount": str(money(principal_out + fine_out)),
            "next_due_date": next_due_date.isoformat() if next_due_date else None,
            "next_due_amount": str(next_due_amount) if next_due_amount is not None else None,
            "missed_installments_count": len(missed_items),
            "active_loans_count": len([l for l in loans if l.status in ("active", "overdue")]),
        },
        "missed_installments": missed_items,
        "recent_payments": [
            {
                "receipt_number": p.receipt_number,
                "loan_reference": loan_refs.get(p.loan_id, ""),
                "payment_date": p.payment_date.isoformat(),
                "amount": str(money(p.amount)),
                "principal_allocated": str(money(p.principal_allocated)),
                "fine_allocated": str(money(p.fine_allocated)),
                "payment_method": p.payment_method,
                "entry_type": p.entry_type,
            }
            for p in recent_payments
        ],
    }

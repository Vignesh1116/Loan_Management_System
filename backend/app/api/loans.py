from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_authorized_loan, get_client_ip, get_current_user, require_admin
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.models.models import Customer, Installment, Loan, ScheduleRevision, User
from app.schemas.schemas import (
    InstallmentOut,
    LoanCreate,
    LoanOut,
    LoanUpdateStatus,
    ReviseScheduleRequest,
)
from app.services.audit import log_audit
from app.services.financial import (
    compute_loan_summary,
    generate_emi_schedule,
    generate_reference,
    get_default_fine,
    money,
    refresh_loan_statuses,
)

router = APIRouter(prefix="/loans", tags=["Loans"])


def serialize_loan(loan: Loan) -> LoanOut:
    summary = compute_loan_summary(loan)
    return LoanOut(
        id=loan.id,
        loan_reference=loan.loan_reference,
        customer_id=loan.customer_id,
        customer_name=loan.customer.full_name if loan.customer else "",
        customer_code=loan.customer.customer_code if loan.customer else "",
        customer_mobile=loan.customer.mobile_number if loan.customer else "",
        original_amount=summary.original_amount,
        interest_rate=Decimal("0.00"),
        frequency=loan.frequency,
        duration_count=loan.duration_count,
        installment_amount=money(loan.installment_amount),
        start_date=loan.start_date,
        first_emi_date=loan.first_emi_date,
        recurring_day=loan.recurring_day,
        fixed_fine_amount=money(loan.fixed_fine_amount),
        status=loan.status,
        purpose=loan.purpose,
        notes=loan.notes,
        total_principal_paid=summary.total_principal_paid,
        principal_outstanding=summary.principal_outstanding,
        total_fines_charged=summary.total_fines_charged,
        total_fines_paid=summary.total_fines_paid,
        total_fines_waived=summary.total_fines_waived,
        fine_outstanding=summary.fine_outstanding,
        total_outstanding=summary.total_outstanding,
        total_collected=summary.total_collected,
        overdue_installments_count=summary.overdue_installments_count,
        missed_installments_total=summary.missed_installments_total,
        next_due_date=summary.next_due_date,
        next_due_amount=summary.next_due_amount,
        created_at=loan.created_at,
    )


def serialize_installment(inst: Installment, loan: Optional[Loan] = None) -> InstallmentOut:
    rem = max(Decimal("0.00"), money(inst.scheduled_amount) - money(inst.principal_paid))
    fine_amount = Decimal("0.00")
    fine_paid = Decimal("0.00")
    fine_waived = Decimal("0.00")
    fine_out = Decimal("0.00")
    fine_status = None
    fine_id = None
    if inst.fine:
        fine_id = inst.fine.id
        fine_amount = money(inst.fine.fine_amount)
        fine_paid = money(inst.fine.paid_amount)
        fine_waived = money(inst.fine.waived_amount)
        fine_out = max(Decimal("0.00"), money(fine_amount - fine_paid - fine_waived))
        fine_status = inst.fine.status

    loan_obj = loan or inst.loan
    return InstallmentOut(
        id=inst.id,
        loan_id=inst.loan_id,
        loan_reference=loan_obj.loan_reference if loan_obj else None,
        customer_id=loan_obj.customer_id if loan_obj else None,
        customer_name=loan_obj.customer.full_name if (loan_obj and loan_obj.customer) else None,
        schedule_version=inst.schedule_version,
        is_original_schedule=inst.is_original_schedule,
        is_current_schedule=inst.is_current_schedule,
        installment_number=inst.installment_number,
        due_date=inst.due_date,
        scheduled_amount=money(inst.scheduled_amount),
        principal_paid=money(inst.principal_paid),
        remaining_amount=rem,
        fine_amount=fine_amount,
        fine_paid=fine_paid,
        fine_waived=fine_waived,
        fine_outstanding=fine_out,
        fine_status=fine_status,
        fine_id=fine_id,
        status=inst.status,
        paid_date=inst.paid_date,
        notes=inst.notes,
    )


@router.get("", response_model=list[LoanOut])
def list_loans(
    customer_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Loan).options(
        joinedload(Loan.customer),
        joinedload(Loan.installments).joinedload(Installment.fine),
        joinedload(Loan.fines),
    )

    if current_user.role == "customer":
        cust = db.query(Customer).filter(Customer.user_id == current_user.id).first()
        if not cust:
            return []
        if customer_id is not None and customer_id != cust.id:
            raise HTTPException(status_code=403, detail="Access denied. Cannot view another customer's loans.")
        query = query.filter(Loan.customer_id == cust.id)
    elif customer_id is not None:
        query = query.filter(Loan.customer_id == customer_id)

    if status_filter:
        query = query.filter(Loan.status == status_filter)
    if search:
        term = f"%{search.strip()}%"
        query = query.join(Customer).filter(
            (Loan.loan_reference.ilike(term))
            | (Customer.full_name.ilike(term))
            | (Customer.mobile_number.ilike(term))
        )

    loans = query.order_by(Loan.created_at.desc()).all()
    for loan in loans:
        refresh_loan_statuses(db, loan)
    db.commit()
    return [serialize_loan(l) for l in loans]


@router.get("/{loan_id}", response_model=LoanOut)
def get_loan(
    loan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    loan = (
        db.query(Loan)
        .options(
            joinedload(Loan.customer),
            joinedload(Loan.installments).joinedload(Installment.fine),
            joinedload(Loan.fines),
        )
        .filter(Loan.id == loan_id)
        .first()
    )
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found.")
    if current_user.role != "admin":
        cust = db.query(Customer).filter(Customer.user_id == current_user.id).first()
        if not cust or cust.id != loan.customer_id:
            raise HTTPException(status_code=403, detail="Access denied. You can only view your own loans.")

    refresh_loan_statuses(db, loan)
    db.commit()
    return serialize_loan(loan)


@router.post("", response_model=LoanOut, status_code=status.HTTP_201_CREATED)
def create_loan(
    payload: LoanCreate,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    customer = db.query(Customer).filter(Customer.id == payload.customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")

    cfg = get_settings()
    if payload.fixed_fine_amount is not None:
        fine_amt = money(payload.fixed_fine_amount)
    elif customer.default_fine_override is not None:
        fine_amt = money(customer.default_fine_override)
    else:
        fine_amt = get_default_fine(db, cfg.DEFAULT_FIXED_FINE)

    schedule = generate_emi_schedule(
        original_amount=payload.original_amount,
        frequency=payload.frequency,
        duration_count=payload.duration_count,
        first_emi_date=payload.first_emi_date,
        recurring_day=payload.recurring_day,
        custom_installment_amount=payload.installment_amount,
    )

    loan = Loan(
        loan_reference=generate_reference("LN"),
        customer_id=customer.id,
        original_amount=money(payload.original_amount),
        interest_rate=Decimal("0.00"),
        frequency=payload.frequency,
        duration_count=payload.duration_count,
        installment_amount=schedule[0][2],
        start_date=payload.start_date,
        first_emi_date=payload.first_emi_date,
        recurring_day=payload.recurring_day,
        fixed_fine_amount=fine_amt,
        status="active",
        purpose=payload.purpose.strip() if payload.purpose else None,
        notes=payload.notes,
        created_by_id=admin.id,
    )
    db.add(loan)
    db.flush()

    for num, due_dt, amt in schedule:
        db.add(
            Installment(
                loan_id=loan.id,
                schedule_version=1,
                is_original_schedule=True,
                is_current_schedule=True,
                installment_number=num,
                due_date=due_dt,
                scheduled_amount=amt,
                principal_paid=Decimal("0.00"),
                status="upcoming",
            )
        )
    db.flush()
    db.refresh(loan)
    refresh_loan_statuses(db, loan)

    log_audit(
        db,
        actor=admin,
        action="create_loan",
        entity_type="loan",
        entity_id=loan.id,
        description=f"Created 0%-interest loan {loan.loan_reference} (₹{loan.original_amount}, {loan.duration_count} {loan.frequency} EMIs) for {customer.full_name}.",
        new_values={
            "loan_reference": loan.loan_reference,
            "customer_id": customer.id,
            "original_amount": str(loan.original_amount),
            "interest_rate": "0.00",
            "frequency": loan.frequency,
            "duration_count": loan.duration_count,
            "fixed_fine_amount": str(loan.fixed_fine_amount),
        },
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(loan)
    return serialize_loan(loan)


@router.patch("/{loan_id}/status", response_model=LoanOut)
def update_loan_status(
    loan_id: int,
    payload: LoanUpdateStatus,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    loan = (
        db.query(Loan)
        .options(joinedload(Loan.customer), joinedload(Loan.installments), joinedload(Loan.fines))
        .filter(Loan.id == loan_id)
        .first()
    )
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found.")

    old_status = loan.status
    loan.status = payload.status
    log_audit(
        db,
        actor=admin,
        action="update_loan_status",
        entity_type="loan",
        entity_id=loan.id,
        description=f"Changed loan {loan.loan_reference} status from '{old_status}' to '{payload.status}'. Reason: {payload.reason}",
        old_values={"status": old_status},
        new_values={"status": payload.status, "reason": payload.reason},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(loan)
    return serialize_loan(loan)


@router.get("/{loan_id}/schedule", response_model=list[InstallmentOut])
def get_loan_schedule(
    loan_id: int,
    include_history: bool = Query(default=False),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    loan = get_authorized_loan(loan_id, current_user, db)
    query = (
        db.query(Installment)
        .options(joinedload(Installment.fine), joinedload(Installment.loan).joinedload(Loan.customer))
        .filter(Installment.loan_id == loan.id)
    )
    if not include_history:
        query = query.filter(Installment.is_current_schedule.is_(True))
    if status_filter:
        query = query.filter(Installment.status == status_filter)

    items = query.order_by(Installment.schedule_version.desc(), Installment.installment_number.asc()).all()
    return [serialize_installment(i, loan) for i in items]


@router.post("/installments/{installment_id}/mark-missed", response_model=InstallmentOut)
def mark_installment_missed(
    installment_id: int,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    inst = (
        db.query(Installment)
        .options(joinedload(Installment.fine), joinedload(Installment.loan).joinedload(Loan.customer))
        .filter(Installment.id == installment_id)
        .first()
    )
    if not inst:
        raise HTTPException(status_code=404, detail="Installment not found.")
    if money(inst.principal_paid) >= money(inst.scheduled_amount):
        raise AppError("Cannot mark a fully paid installment as missed.")

    old_status = inst.status
    inst.status = "missed"
    inst.marked_missed_at = datetime.now(timezone.utc)
    if inst.loan and inst.loan.status not in ("closed", "cancelled"):
        inst.loan.status = "overdue"

    log_audit(
        db,
        actor=admin,
        action="mark_installment_missed",
        entity_type="installment",
        entity_id=inst.id,
        description=f"Marked installment #{inst.installment_number} of loan {inst.loan.loan_reference} as missed (carry-forward preserved).",
        old_values={"status": old_status},
        new_values={"status": "missed"},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(inst)
    return serialize_installment(inst)


@router.post("/{loan_id}/revise-schedule", response_model=list[InstallmentOut])
def revise_loan_schedule(
    loan_id: int,
    payload: ReviseScheduleRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Create a revised schedule version while preserving the original schedule permanently."""
    loan = (
        db.query(Loan)
        .options(joinedload(Loan.installments), joinedload(Loan.customer))
        .filter(Loan.id == loan_id)
        .first()
    )
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found.")

    total_revised = money(sum((money(item.scheduled_amount) for item in payload.installments), Decimal("0.00")))
    if total_revised != money(loan.original_amount):
        raise AppError(
            f"Revised schedule total (₹{total_revised}) must equal the original loan principal (₹{loan.original_amount})."
        )

    current_max_ver = max((i.schedule_version for i in loan.installments), default=1)
    new_ver = current_max_ver + 1

    # Snapshot previous current schedule
    prev_snapshot = [
        {
            "installment_number": i.installment_number,
            "due_date": i.due_date.isoformat(),
            "scheduled_amount": str(i.scheduled_amount),
            "principal_paid": str(i.principal_paid),
            "status": i.status,
        }
        for i in sorted(loan.installments, key=lambda x: x.installment_number)
        if i.is_current_schedule
    ]

    # Mark previous current installments as historical (NEVER delete original schedule!)
    paid_by_num = {}
    for inst in loan.installments:
        if inst.is_current_schedule:
            paid_by_num[inst.installment_number] = (money(inst.principal_paid), inst.paid_date)
            inst.is_current_schedule = False

    new_items: list[Installment] = []
    for item in payload.installments:
        prev_paid, prev_date = paid_by_num.get(item.installment_number, (Decimal("0.00"), None))
        new_inst = Installment(
            loan_id=loan.id,
            schedule_version=new_ver,
            is_original_schedule=False,
            is_current_schedule=True,
            installment_number=item.installment_number,
            due_date=item.due_date,
            scheduled_amount=money(item.scheduled_amount),
            principal_paid=min(prev_paid, money(item.scheduled_amount)),
            paid_date=prev_date,
            status="upcoming",
            notes=f"Revised v{new_ver}: {payload.reason}",
        )
        db.add(new_inst)
        new_items.append(new_inst)

    db.add(
        ScheduleRevision(
            loan_id=loan.id,
            version_number=new_ver,
            reason=payload.reason,
            snapshot_json={"previous_schedule": prev_snapshot},
            approved_by_id=admin.id,
        )
    )
    db.flush()
    db.refresh(loan)
    refresh_loan_statuses(db, loan)

    log_audit(
        db,
        actor=admin,
        action="revise_schedule",
        entity_type="loan",
        entity_id=loan.id,
        description=f"Approved revised EMI schedule v{new_ver} for {loan.loan_reference}. Original schedule preserved. Reason: {payload.reason}",
        old_values={"schedule_version": current_max_ver},
        new_values={"schedule_version": new_ver, "reason": payload.reason},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return [serialize_installment(i, loan) for i in new_items]


@router.get("/schedule/all", response_model=list[InstallmentOut])
def list_all_installments(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    search: Optional[str] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Installment)
        .options(joinedload(Installment.fine), joinedload(Installment.loan).joinedload(Loan.customer))
        .filter(Installment.is_current_schedule.is_(True))
    )
    if status_filter:
        query = query.filter(Installment.status == status_filter)
    if from_date:
        query = query.filter(Installment.due_date >= from_date)
    if to_date:
        query = query.filter(Installment.due_date <= to_date)
    if search:
        term = f"%{search.strip()}%"
        query = query.join(Loan).join(Customer).filter(
            (Customer.full_name.ilike(term))
            | (Customer.mobile_number.ilike(term))
            | (Loan.loan_reference.ilike(term))
        )

    items = query.order_by(Installment.due_date.asc(), Installment.id.asc()).limit(500).all()
    return [serialize_installment(i) for i in items]

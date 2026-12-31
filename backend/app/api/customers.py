from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_client_ip, require_admin
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import hash_password
from app.models.models import (
    AuditLog,
    Customer,
    FineHistory,
    Installment,
    InstallmentFine,
    Loan,
    PaymentAllocation,
    PaymentTransaction,
    ScheduleRevision,
    StatementRecord,
    User,
)
from app.schemas.schemas import CustomerCreateWithLoan, CustomerOut, CustomerUpdate
from app.services.audit import log_audit
from app.services.financial import (
    compute_loan_summary,
    generate_emi_schedule,
    generate_reference,
    get_default_fine,
    money,
    refresh_loan_statuses,
)

router = APIRouter(prefix="/customers", tags=["Customers"])


def _serialize_customer(customer: Customer) -> CustomerOut:
    total_loan = Decimal("0.00")
    total_paid = Decimal("0.00")
    principal_out = Decimal("0.00")
    fine_out = Decimal("0.00")
    overdue_count = 0
    active_count = 0

    for loan in customer.loans:
        if loan.status == "cancelled":
            continue
        summary = compute_loan_summary(loan)
        total_loan = money(total_loan + summary.original_amount)
        total_paid = money(total_paid + summary.total_principal_paid)
        principal_out = money(principal_out + summary.principal_outstanding)
        fine_out = money(fine_out + summary.fine_outstanding)
        overdue_count += summary.overdue_installments_count
        if loan.status in ("active", "overdue"):
            active_count += 1

    return CustomerOut(
        id=customer.id,
        customer_code=customer.customer_code,
        user_id=customer.user_id,
        username=customer.user.username if customer.user else "",
        full_name=customer.full_name,
        mobile_number=customer.mobile_number,
        email=customer.email,
        address=customer.address,
        default_fine_override=customer.default_fine_override,
        notes=customer.notes,
        is_active=customer.is_active,
        created_at=customer.created_at,
        active_loans_count=active_count,
        total_loan_amount=total_loan,
        total_principal_paid=total_paid,
        principal_outstanding=principal_out,
        fine_outstanding=fine_out,
        total_outstanding=money(principal_out + fine_out),
        overdue_installments_count=overdue_count,
    )


@router.get("", response_model=list[CustomerOut])
def list_customers(
    search: Optional[str] = Query(default=None),
    active_only: Optional[bool] = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Customer).options(
        joinedload(Customer.user),
        joinedload(Customer.loans).joinedload(Loan.installments),
        joinedload(Customer.loans).joinedload(Loan.fines),
    )
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Customer.full_name.ilike(term),
                Customer.mobile_number.ilike(term),
                Customer.customer_code.ilike(term),
            )
        )
    if active_only is not None:
        query = query.filter(Customer.is_active == active_only)

    customers = query.order_by(Customer.created_at.desc()).all()
    return [_serialize_customer(c) for c in customers]


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(
    customer_id: int,
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .options(
            joinedload(Customer.user),
            joinedload(Customer.loans).joinedload(Loan.installments),
            joinedload(Customer.loans).joinedload(Loan.fines),
        )
        .filter(Customer.id == customer_id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    return _serialize_customer(customer)


@router.post("", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreateWithLoan,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if db.query(User).filter(User.username == payload.username).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username is already taken.")
    if payload.email and db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered.")

    cfg = get_settings()
    user = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="customer",
        is_active=True,
        must_change_password=False,
    )
    db.add(user)
    db.flush()

    customer = Customer(
        customer_code=generate_reference("CUS"),
        user_id=user.id,
        full_name=payload.full_name.strip(),
        mobile_number=payload.mobile_number,
        email=payload.email,
        address=payload.address,
        default_fine_override=money(payload.fixed_fine_amount) if payload.fixed_fine_amount is not None else None,
        notes=payload.notes,
        is_active=True,
        created_by_id=admin.id,
    )
    db.add(customer)
    db.flush()

    log_audit(
        db,
        actor=admin,
        action="create_customer",
        entity_type="customer",
        entity_id=customer.id,
        description=f"Created customer '{customer.full_name}' ({customer.customer_code}) with login '{user.username}'.",
        new_values={
            "customer_code": customer.customer_code,
            "full_name": customer.full_name,
            "mobile_number": customer.mobile_number,
            "username": user.username,
        },
        ip_address=get_client_ip(request),
    )

    # Optionally create the initial loan in the same atomic transaction
    if payload.loan_amount is not None:
        if not (payload.loan_start_date and payload.payment_frequency and payload.loan_duration and payload.first_emi_date):
            raise AppError(
                "When creating an initial loan, start date, payment frequency, duration, and first EMI date are required."
            )
        rec_day = payload.recurring_day or (
            payload.first_emi_date.isoweekday()
            if payload.payment_frequency == "weekly"
            else payload.first_emi_date.day
        )
        fine_amt = (
            money(payload.fixed_fine_amount)
            if payload.fixed_fine_amount is not None
            else get_default_fine(db, cfg.DEFAULT_FIXED_FINE)
        )
        schedule = generate_emi_schedule(
            original_amount=payload.loan_amount,
            frequency=payload.payment_frequency,
            duration_count=payload.loan_duration,
            first_emi_date=payload.first_emi_date,
            recurring_day=rec_day,
            custom_installment_amount=payload.installment_amount,
        )
        loan = Loan(
            loan_reference=generate_reference("LN"),
            customer_id=customer.id,
            original_amount=money(payload.loan_amount),
            interest_rate=Decimal("0.00"),
            frequency=payload.payment_frequency,
            duration_count=payload.loan_duration,
            installment_amount=schedule[0][2],
            start_date=payload.loan_start_date,
            first_emi_date=payload.first_emi_date,
            recurring_day=rec_day,
            fixed_fine_amount=fine_amt,
            status="active",
            purpose=payload.loan_purpose.strip() if payload.loan_purpose else None,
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
            description=f"Created initial 0%-interest loan {loan.loan_reference} of ₹{loan.original_amount} for {customer.full_name}.",
            new_values={
                "loan_reference": loan.loan_reference,
                "original_amount": str(loan.original_amount),
                "interest_rate": "0.00",
                "frequency": loan.frequency,
                "duration_count": loan.duration_count,
                "fixed_fine_amount": str(loan.fixed_fine_amount),
            },
            ip_address=get_client_ip(request),
        )

    db.commit()
    db.refresh(customer)
    return _serialize_customer(customer)


@router.put("/{customer_id}", response_model=CustomerOut)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    customer = (
        db.query(Customer)
        .options(joinedload(Customer.user), joinedload(Customer.loans).joinedload(Loan.installments), joinedload(Customer.loans).joinedload(Loan.fines))
        .filter(Customer.id == customer_id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    old_values = {
        "full_name": customer.full_name,
        "mobile_number": customer.mobile_number,
        "email": customer.email,
        "is_active": customer.is_active,
        "default_fine_override": str(customer.default_fine_override) if customer.default_fine_override is not None else None,
    }

    if payload.full_name is not None:
        customer.full_name = payload.full_name.strip()
        if customer.user:
            customer.user.full_name = customer.full_name
    if payload.mobile_number is not None:
        customer.mobile_number = payload.mobile_number.strip()
    if payload.email is not None:
        email_val = payload.email.strip().lower() or None
        if email_val and email_val != customer.email:
            exists = db.query(User).filter(User.email == email_val, User.id != customer.user_id).first()
            if exists:
                raise HTTPException(status_code=409, detail="Email is already in use.")
        customer.email = email_val
        if customer.user:
            customer.user.email = email_val
    if payload.address is not None:
        customer.address = payload.address
    if payload.default_fine_override is not None:
        customer.default_fine_override = money(payload.default_fine_override)
    if payload.notes is not None:
        customer.notes = payload.notes
    if payload.is_active is not None:
        customer.is_active = payload.is_active
        if customer.user:
            customer.user.is_active = payload.is_active
    if payload.reset_password and customer.user:
        customer.user.password_hash = hash_password(payload.reset_password)

    new_values = {
        "full_name": customer.full_name,
        "mobile_number": customer.mobile_number,
        "email": customer.email,
        "is_active": customer.is_active,
        "default_fine_override": str(customer.default_fine_override) if customer.default_fine_override is not None else None,
    }

    log_audit(
        db,
        actor=admin,
        action="update_customer",
        entity_type="customer",
        entity_id=customer.id,
        description=f"Updated customer '{customer.full_name}' ({customer.customer_code}).",
        old_values=old_values,
        new_values=new_values,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(customer)
    return _serialize_customer(customer)


@router.delete("/{customer_id}")
def delete_completed_customer(
    customer_id: int,
    request: Request,
    force: bool = Query(default=False),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Delete a customer and their associated loans/schedules/statements.

    Logs an immutable audit entry before removing the customer's records.
    If the customer still has outstanding balance, requires force=true confirmation.
    """
    customer = (
        db.query(Customer)
        .options(
            joinedload(Customer.user),
            joinedload(Customer.loans).joinedload(Loan.installments),
            joinedload(Customer.loans).joinedload(Loan.fines),
        )
        .filter(Customer.id == customer_id)
        .first()
    )
    if not customer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")

    summary = _serialize_customer(customer)
    if not force and summary.total_outstanding > Decimal("0.00"):
        raise AppError(
            f"Cannot remove '{customer.full_name}' because they still have an outstanding balance of ₹{summary.total_outstanding}. "
            "Confirm removal to delete anyway.",
            status_code=400,
        )

    incomplete_loans = [
        l.loan_reference
        for l in customer.loans
        if l.status in ("active", "overdue")
    ]
    if not force and incomplete_loans:
        raise AppError(
            f"Cannot remove '{customer.full_name}' while loan(s) {', '.join(incomplete_loans)} are still active or overdue.",
            status_code=400,
        )

    loan_ids = [l.id for l in customer.loans]
    old_snapshot = {
        "customer_code": customer.customer_code,
        "full_name": customer.full_name,
        "mobile_number": customer.mobile_number,
        "loans_count": len(loan_ids),
        "total_loan_amount": str(summary.total_loan_amount),
        "total_principal_paid": str(summary.total_principal_paid),
    }
    user_id = customer.user_id
    actor_id = admin.id
    actor_username = admin.username
    actor_role = admin.role

    # Detach loaded ORM instances so bulk SQL deletes never trigger stale ORM UPDATEs
    db.expunge_all()

    if loan_ids:
        txn_ids = [
            t.id
            for t in db.query(PaymentTransaction.id).filter(PaymentTransaction.loan_id.in_(loan_ids)).all()
        ]
        if txn_ids:
            db.query(PaymentAllocation).filter(PaymentAllocation.transaction_id.in_(txn_ids)).delete(synchronize_session=False)
            db.query(PaymentTransaction).filter(PaymentTransaction.loan_id.in_(loan_ids)).update(
                {PaymentTransaction.reversed_transaction_id: None}, synchronize_session=False
            )
            db.query(PaymentTransaction).filter(PaymentTransaction.loan_id.in_(loan_ids)).delete(synchronize_session=False)

        fine_ids = [
            f.id
            for f in db.query(InstallmentFine.id).filter(InstallmentFine.loan_id.in_(loan_ids)).all()
        ]
        if fine_ids:
            db.query(FineHistory).filter(FineHistory.fine_id.in_(fine_ids)).delete(synchronize_session=False)
            db.query(InstallmentFine).filter(InstallmentFine.loan_id.in_(loan_ids)).delete(synchronize_session=False)

        db.query(ScheduleRevision).filter(ScheduleRevision.loan_id.in_(loan_ids)).delete(synchronize_session=False)
        db.query(StatementRecord).filter(StatementRecord.loan_id.in_(loan_ids)).delete(synchronize_session=False)
        db.query(Installment).filter(Installment.loan_id.in_(loan_ids)).delete(synchronize_session=False)
        db.query(Loan).filter(Loan.id.in_(loan_ids)).delete(synchronize_session=False)

    # Remove any standalone statement records tied to customer
    db.query(StatementRecord).filter(StatementRecord.customer_id == customer_id).delete(synchronize_session=False)
    db.query(Customer).filter(Customer.id == customer_id).delete(synchronize_session=False)
    if user_id:
        # Null out any audit log actor_id referencing the deleted customer user
        db.query(AuditLog).filter(AuditLog.actor_id == user_id).update(
            {AuditLog.actor_id: None}, synchronize_session=False
        )
        db.query(User).filter(User.id == user_id, User.role != "admin").delete(synchronize_session=False)

    db.add(
        AuditLog(
            actor_id=actor_id,
            actor_username=actor_username,
            actor_role=actor_role,
            action="delete_customer",
            entity_type="customer",
            entity_id=str(customer_id),
            description=f"Removed customer '{old_snapshot['full_name']}' ({old_snapshot['customer_code']}).",
            old_values=old_snapshot,
            ip_address=get_client_ip(request),
        )
    )
    db.commit()
    return {"message": f"Customer '{old_snapshot['full_name']}' removed successfully."}

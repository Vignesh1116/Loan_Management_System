from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_client_ip, get_current_user, require_admin
from app.core.database import get_db
from app.core.errors import AppError
from app.models.models import Customer, Installment, Loan, PaymentAllocation, PaymentTransaction, User
from app.schemas.schemas import (
    PaymentAllocationOut,
    PaymentCreate,
    PaymentOut,
    PaymentReverseRequest,
)
from app.services.audit import log_audit
from app.services.financial import (
    money,
    preview_payment_allocation,
    record_payment_fifo,
    reverse_payment_entry,
)

router = APIRouter(prefix="/payments", tags=["Payments"])


def _serialize_payment(txn: PaymentTransaction, db: Session) -> PaymentOut:
    loan = txn.loan
    customer = db.query(Customer).filter(Customer.id == txn.customer_id).first()
    recorder = db.query(User).filter(User.id == txn.recorded_by_id).first()
    alloc_out: list[PaymentAllocationOut] = []
    for a in txn.allocations:
        inst_num = a.installment.installment_number if a.installment else None
        alloc_out.append(
            PaymentAllocationOut(
                allocation_type=a.allocation_type,
                installment_id=a.installment_id,
                installment_number=inst_num,
                fine_id=a.fine_id,
                amount=money(a.amount),
            )
        )
    return PaymentOut(
        id=txn.id,
        receipt_number=txn.receipt_number,
        customer_id=txn.customer_id,
        customer_name=customer.full_name if customer else "",
        loan_id=txn.loan_id,
        loan_reference=loan.loan_reference if loan else "",
        entry_type=txn.entry_type,
        reversed_transaction_id=txn.reversed_transaction_id,
        is_reversed=txn.is_reversed,
        payment_date=txn.payment_date,
        amount=money(txn.amount),
        principal_allocated=money(txn.principal_allocated),
        fine_allocated=money(txn.fine_allocated),
        excess_amount=money(txn.excess_amount),
        payment_method=txn.payment_method,
        transaction_reference=txn.transaction_reference,
        notes=txn.notes,
        recorded_by_username=recorder.username if recorder else None,
        created_at=txn.created_at,
        allocations=alloc_out,
    )


@router.get("", response_model=list[PaymentOut])
def list_payments(
    customer_id: Optional[int] = Query(default=None),
    loan_id: Optional[int] = Query(default=None),
    from_date: Optional[date] = Query(default=None),
    to_date: Optional[date] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(PaymentTransaction).options(
        joinedload(PaymentTransaction.loan),
        joinedload(PaymentTransaction.allocations).joinedload(PaymentAllocation.installment),
    )

    if current_user.role == "customer":
        cust = db.query(Customer).filter(Customer.user_id == current_user.id).first()
        if not cust:
            return []
        if customer_id is not None and customer_id != cust.id:
            raise HTTPException(status_code=403, detail="Access denied. Cannot view another customer's payments.")
        query = query.filter(PaymentTransaction.customer_id == cust.id)
    elif customer_id is not None:
        query = query.filter(PaymentTransaction.customer_id == customer_id)

    if loan_id is not None:
        if current_user.role == "customer":
            loan = db.query(Loan).filter(Loan.id == loan_id).first()
            cust = db.query(Customer).filter(Customer.user_id == current_user.id).first()
            if loan and cust and loan.customer_id != cust.id:
                raise HTTPException(status_code=403, detail="Access denied.")
        query = query.filter(PaymentTransaction.loan_id == loan_id)

    if from_date:
        query = query.filter(PaymentTransaction.payment_date >= from_date)
    if to_date:
        query = query.filter(PaymentTransaction.payment_date <= to_date)

    txns = query.order_by(PaymentTransaction.payment_date.desc(), PaymentTransaction.id.desc()).all()
    return [_serialize_payment(t, db) for t in txns]


@router.get("/preview")
def preview_allocation(
    loan_id: int = Query(...),
    amount: Decimal = Query(..., gt=Decimal("0.00")),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    loan = (
        db.query(Loan)
        .options(joinedload(Loan.installments), joinedload(Loan.fines))
        .filter(Loan.id == loan_id)
        .first()
    )
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found.")
    plan = preview_payment_allocation(loan, amount)
    return {
        "amount": str(plan["amount"]),
        "principal_allocated": str(plan["principal_allocated"]),
        "fine_allocated": str(plan["fine_allocated"]),
        "excess_amount": str(plan["excess_amount"]),
        "allocation_order": "1. Oldest unpaid installment principal first (FIFO). 2. Oldest unpaid fines second.",
        "allocations": [
            {**a, "amount": str(a["amount"])} for a in plan["allocations"]
        ],
    }


@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def create_payment(
    payload: PaymentCreate,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    loan = (
        db.query(Loan)
        .options(joinedload(Loan.installments), joinedload(Loan.fines), joinedload(Loan.customer))
        .filter(Loan.id == payload.loan_id)
        .with_for_update(of=Loan)
        .first()
    )
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found.")
    if loan.customer_id != payload.customer_id:
        raise AppError("Selected loan does not belong to the selected customer.")

    txn = record_payment_fifo(
        db,
        loan=loan,
        actor=admin,
        payment_date=payload.payment_date,
        amount=payload.amount,
        payment_method=payload.payment_method,
        transaction_reference=payload.transaction_reference,
        notes=payload.notes,
        confirm_excess=payload.confirm_excess,
        idempotency_key=payload.idempotency_key,
    )

    log_audit(
        db,
        actor=admin,
        action="record_payment",
        entity_type="payment",
        entity_id=txn.id,
        description=(
            f"Recorded payment {txn.receipt_number} of ₹{txn.amount} on loan {loan.loan_reference} "
            f"(Principal: ₹{txn.principal_allocated}, Fine: ₹{txn.fine_allocated}, Excess: ₹{txn.excess_amount})."
        ),
        new_values={
            "receipt_number": txn.receipt_number,
            "loan_reference": loan.loan_reference,
            "amount": str(txn.amount),
            "principal_allocated": str(txn.principal_allocated),
            "fine_allocated": str(txn.fine_allocated),
            "payment_method": txn.payment_method,
            "payment_date": txn.payment_date.isoformat(),
        },
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(txn)
    return _serialize_payment(txn, db)


@router.post("/{transaction_id}/reverse", response_model=PaymentOut)
def reverse_payment(
    transaction_id: int,
    payload: PaymentReverseRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    original = (
        db.query(PaymentTransaction)
        .options(joinedload(PaymentTransaction.allocations))
        .filter(PaymentTransaction.id == transaction_id)
        .first()
    )
    if not original:
        raise HTTPException(status_code=404, detail="Payment transaction not found.")

    loan = (
        db.query(Loan)
        .options(joinedload(Loan.installments), joinedload(Loan.fines))
        .filter(Loan.id == original.loan_id)
        .first()
    )
    if not loan:
        raise HTTPException(status_code=404, detail="Associated loan not found.")

    rev_txn = reverse_payment_entry(
        db,
        original_txn=original,
        loan=loan,
        actor=admin,
        reason=payload.reason,
    )

    log_audit(
        db,
        actor=admin,
        action="reverse_payment",
        entity_type="payment",
        entity_id=rev_txn.id,
        description=f"Reversed payment {original.receipt_number} via counter-entry {rev_txn.receipt_number}. Reason: {payload.reason}",
        old_values={"original_receipt": original.receipt_number, "original_amount": str(original.amount)},
        new_values={"reversal_receipt": rev_txn.receipt_number, "reason": payload.reason},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(rev_txn)
    return _serialize_payment(rev_txn, db)

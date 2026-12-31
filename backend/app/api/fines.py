from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_client_ip, get_current_user, require_admin
from app.core.database import get_db
from app.core.errors import AppError
from app.models.models import Customer, FineHistory, Installment, InstallmentFine, Loan, User
from app.schemas.schemas import (
    ApplyFineRequest,
    FineHistoryOut,
    FineOut,
    ModifyFineRequest,
    WaiveFineRequest,
)
from app.services.audit import log_audit
from app.services.financial import money, refresh_fine_status, refresh_loan_statuses

router = APIRouter(prefix="/fines", tags=["Fines"])


def _serialize_fine(fine: InstallmentFine, db: Session) -> FineOut:
    customer = db.query(Customer).filter(Customer.id == fine.customer_id).first()
    users = {u.id: u.username for u in db.query(User).all()}
    outstanding = max(
        Decimal("0.00"),
        money(money(fine.fine_amount) - money(fine.paid_amount) - money(fine.waived_amount)),
    )
    return FineOut(
        id=fine.id,
        loan_id=fine.loan_id,
        loan_reference=fine.loan.loan_reference if fine.loan else "",
        customer_id=fine.customer_id,
        customer_name=customer.full_name if customer else "",
        installment_id=fine.installment_id,
        installment_number=fine.installment.installment_number if fine.installment else 0,
        installment_due_date=fine.installment.due_date if fine.installment else date.today(),
        fine_amount=money(fine.fine_amount),
        paid_amount=money(fine.paid_amount),
        waived_amount=money(fine.waived_amount),
        outstanding_amount=outstanding,
        status=fine.status,
        applied_reason=fine.applied_reason,
        applied_at=fine.applied_at,
        history=[
            FineHistoryOut(
                id=h.id,
                fine_id=h.fine_id,
                action=h.action,
                previous_amount=money(h.previous_amount) if h.previous_amount is not None else None,
                new_amount=money(h.new_amount),
                reason=h.reason,
                actor_username=users.get(h.actor_id),
                created_at=h.created_at,
            )
            for h in fine.history
        ],
    )


@router.get("", response_model=list[FineOut])
def list_fines(
    customer_id: Optional[int] = Query(default=None),
    loan_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(InstallmentFine).options(
        joinedload(InstallmentFine.loan),
        joinedload(InstallmentFine.installment),
        joinedload(InstallmentFine.history),
    )

    if current_user.role == "customer":
        cust = db.query(Customer).filter(Customer.user_id == current_user.id).first()
        if not cust:
            return []
        if customer_id is not None and customer_id != cust.id:
            raise HTTPException(status_code=403, detail="Access denied.")
        query = query.filter(InstallmentFine.customer_id == cust.id)
    elif customer_id is not None:
        query = query.filter(InstallmentFine.customer_id == customer_id)

    if loan_id is not None:
        query = query.filter(InstallmentFine.loan_id == loan_id)
    if status_filter:
        query = query.filter(InstallmentFine.status == status_filter)

    fines = query.order_by(InstallmentFine.applied_at.desc()).all()
    return [_serialize_fine(f, db) for f in fines]


@router.post("/apply", response_model=FineOut, status_code=status.HTTP_201_CREATED)
def apply_fine(
    payload: ApplyFineRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    inst = (
        db.query(Installment)
        .options(joinedload(Installment.loan), joinedload(Installment.fine))
        .filter(Installment.id == payload.installment_id)
        .first()
    )
    if not inst:
        raise HTTPException(status_code=404, detail="Installment not found.")
    if money(inst.principal_paid) >= money(inst.scheduled_amount):
        raise AppError("Cannot apply a fine to a fully paid installment.")
    if inst.fine is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A fine has already been applied to this installment. Duplicate fines are not allowed.",
        )

    loan = inst.loan
    fine_amount = money(payload.fine_amount) if payload.fine_amount is not None else money(loan.fixed_fine_amount)
    if fine_amount <= Decimal("0.00"):
        raise AppError("Fine amount must be greater than zero.")

    fine = InstallmentFine(
        loan_id=loan.id,
        customer_id=loan.customer_id,
        installment_id=inst.id,
        fine_amount=fine_amount,
        paid_amount=Decimal("0.00"),
        waived_amount=Decimal("0.00"),
        status="unpaid",
        applied_reason=payload.reason,
        applied_by_id=admin.id,
    )
    db.add(fine)
    db.flush()

    db.add(
        FineHistory(
            fine_id=fine.id,
            action="applied",
            previous_amount=Decimal("0.00"),
            new_amount=fine_amount,
            reason=payload.reason,
            actor_id=admin.id,
        )
    )

    log_audit(
        db,
        actor=admin,
        action="apply_fine",
        entity_type="fine",
        entity_id=fine.id,
        description=f"Applied fixed fine of ₹{fine_amount} to installment #{inst.installment_number} of loan {loan.loan_reference}. Reason: {payload.reason}",
        new_values={
            "installment_number": inst.installment_number,
            "loan_reference": loan.loan_reference,
            "fine_amount": str(fine_amount),
            "reason": payload.reason,
        },
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(fine)
    return _serialize_fine(fine, db)


@router.put("/{fine_id}", response_model=FineOut)
def modify_fine(
    fine_id: int,
    payload: ModifyFineRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    fine = (
        db.query(InstallmentFine)
        .options(joinedload(InstallmentFine.loan).joinedload(Loan.installments), joinedload(InstallmentFine.loan).joinedload(Loan.fines), joinedload(InstallmentFine.installment), joinedload(InstallmentFine.history))
        .filter(InstallmentFine.id == fine_id)
        .first()
    )
    if not fine:
        raise HTTPException(status_code=404, detail="Fine record not found.")

    old_amount = money(fine.fine_amount)
    new_amount = money(payload.new_amount)
    if new_amount < money(fine.paid_amount):
        raise AppError(f"Fine amount cannot be less than already paid amount (₹{fine.paid_amount}).")

    fine.fine_amount = new_amount
    if money(fine.waived_amount) > money(new_amount - money(fine.paid_amount)):
        fine.waived_amount = max(Decimal("0.00"), money(new_amount - money(fine.paid_amount)))
    refresh_fine_status(fine)

    db.add(
        FineHistory(
            fine_id=fine.id,
            action="modified",
            previous_amount=old_amount,
            new_amount=new_amount,
            reason=payload.reason,
            actor_id=admin.id,
        )
    )
    refresh_loan_statuses(db, fine.loan)

    log_audit(
        db,
        actor=admin,
        action="modify_fine",
        entity_type="fine",
        entity_id=fine.id,
        description=f"Modified fine #{fine.id} on loan {fine.loan.loan_reference} from ₹{old_amount} to ₹{new_amount}. Reason: {payload.reason}",
        old_values={"fine_amount": str(old_amount)},
        new_values={"fine_amount": str(new_amount), "reason": payload.reason},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(fine)
    return _serialize_fine(fine, db)


@router.post("/{fine_id}/waive", response_model=FineOut)
def waive_fine(
    fine_id: int,
    payload: WaiveFineRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    fine = (
        db.query(InstallmentFine)
        .options(joinedload(InstallmentFine.loan).joinedload(Loan.installments), joinedload(InstallmentFine.loan).joinedload(Loan.fines), joinedload(InstallmentFine.installment), joinedload(InstallmentFine.history))
        .filter(InstallmentFine.id == fine_id)
        .first()
    )
    if not fine:
        raise HTTPException(status_code=404, detail="Fine record not found.")

    outstanding = max(
        Decimal("0.00"),
        money(money(fine.fine_amount) - money(fine.paid_amount) - money(fine.waived_amount)),
    )
    if outstanding <= Decimal("0.00"):
        raise AppError("This fine has no outstanding balance to waive.")

    waive_amt = money(payload.waive_amount) if payload.waive_amount is not None else outstanding
    if waive_amt > outstanding:
        raise AppError(f"Waive amount (₹{waive_amt}) cannot exceed remaining fine balance (₹{outstanding}).")

    prev_waived = money(fine.waived_amount)
    fine.waived_amount = money(prev_waived + waive_amt)
    refresh_fine_status(fine)

    db.add(
        FineHistory(
            fine_id=fine.id,
            action="waived",
            previous_amount=prev_waived,
            new_amount=money(fine.waived_amount),
            reason=payload.reason,
            actor_id=admin.id,
        )
    )
    refresh_loan_statuses(db, fine.loan)

    log_audit(
        db,
        actor=admin,
        action="waive_fine",
        entity_type="fine",
        entity_id=fine.id,
        description=f"Waived ₹{waive_amt} of fine #{fine.id} on loan {fine.loan.loan_reference}. Reason: {payload.reason}",
        old_values={"waived_amount": str(prev_waived), "outstanding": str(outstanding)},
        new_values={"waived_amount": str(fine.waived_amount), "waive_delta": str(waive_amt), "reason": payload.reason},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(fine)
    return _serialize_fine(fine, db)

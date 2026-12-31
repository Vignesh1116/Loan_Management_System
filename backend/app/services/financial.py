import calendar
import secrets
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from dateutil.relativedelta import relativedelta
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.models import (
    AppSetting,
    FineHistory,
    Installment,
    InstallmentFine,
    Loan,
    PaymentAllocation,
    PaymentTransaction,
    User,
)

TWO_PLACES = Decimal("0.01")


def money(value: Decimal | int | str) -> Decimal:
    return Decimal(str(value)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def generate_reference(prefix: str) -> str:
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    token = secrets.token_hex(3).upper()
    return f"{prefix}-{today}-{token}"


def get_default_fine(db: Session, fallback: Decimal = Decimal("100.00")) -> Decimal:
    setting = db.query(AppSetting).filter(AppSetting.key == "default_fixed_fine").first()
    if setting:
        try:
            return money(setting.value)
        except Exception:
            return money(fallback)
    return money(fallback)


def _clamp_day(year: int, month: int, day: int) -> date:
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day, last_day))


def generate_installment_dates(
    first_emi_date: date,
    frequency: str,
    duration_count: int,
    recurring_day: int,
) -> list[date]:
    dates: list[date] = []
    if frequency == "weekly":
        current = first_emi_date
        for i in range(duration_count):
            dates.append(current + timedelta(days=7 * i))
        return dates

    # Monthly frequency: first EMI is exact first_emi_date; subsequent follow recurring_day
    for i in range(duration_count):
        if i == 0:
            dates.append(first_emi_date)
        else:
            target = first_emi_date + relativedelta(months=i)
            dates.append(_clamp_day(target.year, target.month, recurring_day))
    return dates


def generate_emi_schedule(
    original_amount: Decimal,
    frequency: str,
    duration_count: int,
    first_emi_date: date,
    recurring_day: int,
    custom_installment_amount: Optional[Decimal] = None,
) -> list[tuple[int, date, Decimal]]:
    """Generate 0%-interest installment schedule.

    Always ensures SUM(scheduled_amount) == original_amount exactly by adjusting
    the final installment to absorb rounding differences.
    """
    total = money(original_amount)
    if total <= Decimal("0.00"):
        raise AppError("Loan amount must be greater than zero.")
    if duration_count <= 0:
        raise AppError("Duration must be at least 1 installment.")

    if custom_installment_amount is not None:
        base_installment = money(custom_installment_amount)
        if base_installment <= Decimal("0.00"):
            raise AppError("Installment amount must be greater than zero.")
        if duration_count > 1:
            preceding_total = base_installment * (duration_count - 1)
            final_installment = money(total - preceding_total)
            if final_installment <= Decimal("0.00"):
                raise AppError(
                    f"Installment amount ({base_installment}) for {duration_count} installments "
                    f"exceeds loan principal ({total}). Reduce installment amount or duration."
                )
        else:
            final_installment = total
    else:
        base_installment = (total / Decimal(duration_count)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
        final_installment = money(total - base_installment * (duration_count - 1))
        if final_installment <= Decimal("0.00"):
            base_installment = (total / Decimal(duration_count)).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
            final_installment = money(total - base_installment * (duration_count - 1))

    dates = generate_installment_dates(first_emi_date, frequency, duration_count, recurring_day)
    schedule: list[tuple[int, date, Decimal]] = []
    for idx in range(duration_count):
        num = idx + 1
        amt = final_installment if num == duration_count else base_installment
        schedule.append((num, dates[idx], amt))

    # Double-check zero-interest invariant
    schedule_sum = sum((item[2] for item in schedule), Decimal("0.00"))
    if money(schedule_sum) != total:
        raise AppError("Schedule rounding invariant failed; total does not equal loan principal.")
    return schedule


@dataclass
class LoanSummary:
    original_amount: Decimal
    total_principal_paid: Decimal
    principal_outstanding: Decimal
    total_fines_charged: Decimal
    total_fines_paid: Decimal
    total_fines_waived: Decimal
    fine_outstanding: Decimal
    total_outstanding: Decimal
    total_collected: Decimal
    overdue_installments_count: int
    missed_installments_total: Decimal
    next_due_date: Optional[date]
    next_due_amount: Optional[Decimal]


def compute_loan_summary(loan: Loan, as_of: Optional[date] = None) -> LoanSummary:
    today = as_of or date.today()
    current_installments = [i for i in loan.installments if i.is_current_schedule]

    original_amount = money(loan.original_amount)
    principal_paid = money(sum((money(i.principal_paid) for i in current_installments), Decimal("0.00")))
    principal_outstanding = max(Decimal("0.00"), money(original_amount - principal_paid))

    total_fines_charged = money(sum((money(f.fine_amount) for f in loan.fines), Decimal("0.00")))
    total_fines_paid = money(sum((money(f.paid_amount) for f in loan.fines), Decimal("0.00")))
    total_fines_waived = money(sum((money(f.waived_amount) for f in loan.fines), Decimal("0.00")))
    fine_outstanding = max(
        Decimal("0.00"),
        money(total_fines_charged - total_fines_paid - total_fines_waived),
    )

    total_outstanding = money(principal_outstanding + fine_outstanding)
    total_collected = money(principal_paid + total_fines_paid)

    overdue_items = [
        i for i in current_installments
        if i.status in ("overdue", "missed")
        or (i.due_date < today and money(i.principal_paid) < money(i.scheduled_amount))
    ]
    missed_total = money(
        sum((max(Decimal("0.00"), money(i.scheduled_amount) - money(i.principal_paid)) for i in overdue_items), Decimal("0.00"))
    )

    unpaid_upcoming = sorted(
        [i for i in current_installments if money(i.principal_paid) < money(i.scheduled_amount)],
        key=lambda x: (x.due_date, x.installment_number),
    )
    next_due_date = unpaid_upcoming[0].due_date if unpaid_upcoming else None
    next_due_amount = (
        money(money(unpaid_upcoming[0].scheduled_amount) - money(unpaid_upcoming[0].principal_paid))
        if unpaid_upcoming
        else None
    )

    return LoanSummary(
        original_amount=original_amount,
        total_principal_paid=principal_paid,
        principal_outstanding=principal_outstanding,
        total_fines_charged=total_fines_charged,
        total_fines_paid=total_fines_paid,
        total_fines_waived=total_fines_waived,
        fine_outstanding=fine_outstanding,
        total_outstanding=total_outstanding,
        total_collected=total_collected,
        overdue_installments_count=len(overdue_items),
        missed_installments_total=missed_total,
        next_due_date=next_due_date,
        next_due_amount=next_due_amount,
    )


def refresh_installment_status(inst: Installment, today: Optional[date] = None) -> None:
    ref = today or date.today()
    scheduled = money(inst.scheduled_amount)
    paid = money(inst.principal_paid)

    if paid >= scheduled:
        inst.status = "paid"
        return

    if inst.due_date < ref:
        # Preserve explicit 'missed' marker if already set; otherwise mark 'overdue'
        if inst.status != "missed":
            inst.status = "overdue"
    elif paid > Decimal("0.00"):
        inst.status = "partially_paid"
    elif inst.due_date == ref:
        inst.status = "pending"
    else:
        inst.status = "upcoming"


def refresh_loan_statuses(db: Session, loan: Loan, today: Optional[date] = None) -> LoanSummary:
    ref = today or date.today()
    for inst in loan.installments:
        if inst.is_current_schedule:
            refresh_installment_status(inst, ref)

    summary = compute_loan_summary(loan, ref)

    if loan.status not in ("closed", "cancelled"):
        if summary.principal_outstanding == Decimal("0.00") and summary.fine_outstanding == Decimal("0.00"):
            loan.status = "completed"
        elif summary.overdue_installments_count > 0:
            loan.status = "overdue"
        else:
            loan.status = "active"
    db.flush()
    return summary


def refresh_fine_status(fine: InstallmentFine) -> None:
    remaining = money(money(fine.fine_amount) - money(fine.paid_amount) - money(fine.waived_amount))
    if remaining <= Decimal("0.00"):
        if money(fine.waived_amount) >= money(fine.fine_amount) and money(fine.paid_amount) == Decimal("0.00"):
            fine.status = "waived"
        else:
            fine.status = "paid"
    elif money(fine.paid_amount) > Decimal("0.00"):
        fine.status = "partially_paid"
    else:
        fine.status = "unpaid"


def preview_payment_allocation(
    loan: Loan,
    amount: Decimal,
) -> dict:
    """Dry-run FIFO allocation:
    1. Oldest unpaid/partially paid installment principal first (by due_date, installment_number).
    2. Oldest unpaid/partially paid fines second (by applied_at, id).
    3. Any remainder is excess_amount.
    """
    remaining = money(amount)
    allocations: list[dict] = []
    principal_total = Decimal("0.00")
    fine_total = Decimal("0.00")

    current_insts = sorted(
        [i for i in loan.installments if i.is_current_schedule],
        key=lambda x: (x.due_date, x.installment_number),
    )

    for inst in current_insts:
        if remaining <= Decimal("0.00"):
            break
        due = money(money(inst.scheduled_amount) - money(inst.principal_paid))
        if due <= Decimal("0.00"):
            continue
        alloc = min(remaining, due)
        allocations.append({
            "allocation_type": "principal",
            "installment_id": inst.id,
            "installment_number": inst.installment_number,
            "due_date": inst.due_date.isoformat(),
            "amount": alloc,
        })
        principal_total = money(principal_total + alloc)
        remaining = money(remaining - alloc)

    fines = sorted(loan.fines, key=lambda x: (x.applied_at, x.id))
    for fine in fines:
        if remaining <= Decimal("0.00"):
            break
        fine_due = money(money(fine.fine_amount) - money(fine.paid_amount) - money(fine.waived_amount))
        if fine_due <= Decimal("0.00"):
            continue
        alloc = min(remaining, fine_due)
        allocations.append({
            "allocation_type": "fine",
            "fine_id": fine.id,
            "installment_id": fine.installment_id,
            "amount": alloc,
        })
        fine_total = money(fine_total + alloc)
        remaining = money(remaining - alloc)

    return {
        "amount": money(amount),
        "principal_allocated": principal_total,
        "fine_allocated": fine_total,
        "excess_amount": remaining,
        "allocations": allocations,
    }


def record_payment_fifo(
    db: Session,
    *,
    loan: Loan,
    actor: User,
    payment_date: date,
    amount: Decimal,
    payment_method: str,
    transaction_reference: Optional[str] = None,
    notes: Optional[str] = None,
    confirm_excess: bool = False,
    idempotency_key: Optional[str] = None,
) -> PaymentTransaction:
    """Atomically record a payment and allocate FIFO using exact Decimal math."""
    pay_amount = money(amount)
    if pay_amount <= Decimal("0.00"):
        raise AppError("Payment amount must be greater than zero.")

    if loan.status == "cancelled":
        raise AppError("Cannot record payments on a cancelled loan.")

    if idempotency_key:
        existing = (
            db.query(PaymentTransaction)
            .filter(PaymentTransaction.idempotency_key == idempotency_key)
            .first()
        )
        if existing:
            raise AppError("Duplicate payment request detected (idempotency key already used).", status_code=409)

    plan = preview_payment_allocation(loan, pay_amount)
    if plan["excess_amount"] > Decimal("0.00") and not confirm_excess:
        raise AppError(
            f"Payment exceeds total due balance by ₹{plan['excess_amount']}. "
            "Admin confirmation (confirm_excess=true) is required to record an advance/excess payment.",
            status_code=400,
        )

    txn = PaymentTransaction(
        receipt_number=generate_reference("RCP"),
        idempotency_key=idempotency_key,
        customer_id=loan.customer_id,
        loan_id=loan.id,
        entry_type="payment",
        payment_date=payment_date,
        amount=pay_amount,
        principal_allocated=plan["principal_allocated"],
        fine_allocated=plan["fine_allocated"],
        excess_amount=plan["excess_amount"],
        payment_method=payment_method,
        transaction_reference=transaction_reference,
        notes=notes,
        recorded_by_id=actor.id,
    )
    db.add(txn)
    db.flush()

    inst_map = {i.id: i for i in loan.installments}
    fine_map = {f.id: f for f in loan.fines}

    for item in plan["allocations"]:
        alloc_amt = money(item["amount"])
        if item["allocation_type"] == "principal":
            inst = inst_map[item["installment_id"]]
            inst.principal_paid = money(money(inst.principal_paid) + alloc_amt)
            if money(inst.principal_paid) >= money(inst.scheduled_amount):
                inst.status = "paid"
                inst.paid_date = payment_date
            else:
                inst.status = "partially_paid"
                inst.paid_date = payment_date
            db.add(
                PaymentAllocation(
                    transaction_id=txn.id,
                    allocation_type="principal",
                    installment_id=inst.id,
                    amount=alloc_amt,
                )
            )
        else:
            fine = fine_map[item["fine_id"]]
            fine.paid_amount = money(money(fine.paid_amount) + alloc_amt)
            refresh_fine_status(fine)
            db.add(
                FineHistory(
                    fine_id=fine.id,
                    action="payment",
                    previous_amount=money(money(fine.paid_amount) - alloc_amt),
                    new_amount=money(fine.paid_amount),
                    reason=f"Payment allocated via receipt {txn.receipt_number}",
                    actor_id=actor.id,
                )
            )
            db.add(
                PaymentAllocation(
                    transaction_id=txn.id,
                    allocation_type="fine",
                    installment_id=fine.installment_id,
                    fine_id=fine.id,
                    amount=alloc_amt,
                )
            )

    refresh_loan_statuses(db, loan)
    return txn


def reverse_payment_entry(
    db: Session,
    *,
    original_txn: PaymentTransaction,
    loan: Loan,
    actor: User,
    reason: str,
) -> PaymentTransaction:
    """Create an immutable reversal counter-entry instead of deleting the original transaction."""
    if original_txn.entry_type != "payment":
        raise AppError("Only original payment transactions can be reversed.")
    if original_txn.is_reversed:
        raise AppError("This transaction has already been reversed.", status_code=409)

    original_txn.is_reversed = True
    rev_txn = PaymentTransaction(
        receipt_number=generate_reference("REV"),
        customer_id=original_txn.customer_id,
        loan_id=original_txn.loan_id,
        entry_type="reversal",
        reversed_transaction_id=original_txn.id,
        payment_date=date.today(),
        amount=-money(original_txn.amount),
        principal_allocated=-money(original_txn.principal_allocated),
        fine_allocated=-money(original_txn.fine_allocated),
        excess_amount=-money(original_txn.excess_amount),
        payment_method=original_txn.payment_method,
        transaction_reference=f"REV-{original_txn.receipt_number}",
        notes=f"Reversal of {original_txn.receipt_number}: {reason}",
        recorded_by_id=actor.id,
    )
    db.add(rev_txn)
    db.flush()

    inst_map = {i.id: i for i in loan.installments}
    fine_map = {f.id: f for f in loan.fines}

    for alloc in original_txn.allocations:
        alloc_amt = money(alloc.amount)
        if alloc.allocation_type == "principal" and alloc.installment_id in inst_map:
            inst = inst_map[alloc.installment_id]
            inst.principal_paid = max(Decimal("0.00"), money(money(inst.principal_paid) - alloc_amt))
            if inst.principal_paid == Decimal("0.00"):
                inst.paid_date = None
            refresh_installment_status(inst)
            db.add(
                PaymentAllocation(
                    transaction_id=rev_txn.id,
                    allocation_type="principal",
                    installment_id=inst.id,
                    amount=-alloc_amt,
                )
            )
        elif alloc.allocation_type == "fine" and alloc.fine_id in fine_map:
            fine = fine_map[alloc.fine_id]
            prev_paid = money(fine.paid_amount)
            fine.paid_amount = max(Decimal("0.00"), money(prev_paid - alloc_amt))
            refresh_fine_status(fine)
            db.add(
                FineHistory(
                    fine_id=fine.id,
                    action="reversal",
                    previous_amount=prev_paid,
                    new_amount=money(fine.paid_amount),
                    reason=f"Reversed receipt {original_txn.receipt_number}: {reason}",
                    actor_id=actor.id,
                )
            )
            db.add(
                PaymentAllocation(
                    transaction_id=rev_txn.id,
                    allocation_type="fine",
                    installment_id=fine.installment_id,
                    fine_id=fine.id,
                    amount=-alloc_amt,
                )
            )

    refresh_loan_statuses(db, loan)
    return rev_txn

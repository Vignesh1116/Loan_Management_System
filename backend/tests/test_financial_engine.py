from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.core.errors import AppError
from app.models.models import Customer, Installment, InstallmentFine, Loan, User
from app.services.financial import (
    compute_loan_summary,
    generate_emi_schedule,
    money,
    record_payment_fifo,
    refresh_loan_statuses,
    reverse_payment_entry,
)


def _setup_loan(
    db_session,
    amount: Decimal,
    frequency: str,
    duration: int,
    first_emi_date: date,
    fine: Decimal = Decimal("100.00"),
) -> tuple[Loan, User]:
    admin = db_session.query(User).filter(User.role == "admin").first()
    u = User(username=f"cust_{id(amount)}_{duration}", full_name="Test Customer", password_hash="x", role="customer")
    db_session.add(u)
    db_session.flush()
    c = Customer(customer_code=f"CUS-{u.id}", user_id=u.id, full_name="Test Customer", mobile_number="9999999999")
    db_session.add(c)
    db_session.flush()

    rec_day = first_emi_date.isoweekday() if frequency == "weekly" else first_emi_date.day
    sched = generate_emi_schedule(amount, frequency, duration, first_emi_date, rec_day)
    loan = Loan(
        loan_reference=f"LN-TEST-{u.id}",
        customer_id=c.id,
        original_amount=money(amount),
        interest_rate=Decimal("0.00"),
        frequency=frequency,
        duration_count=duration,
        installment_amount=sched[0][2],
        start_date=first_emi_date - timedelta(days=30),
        first_emi_date=first_emi_date,
        recurring_day=rec_day,
        fixed_fine_amount=money(fine),
        status="active",
        created_by_id=admin.id,
    )
    db_session.add(loan)
    db_session.flush()
    for num, dt, amt in sched:
        db_session.add(
            Installment(
                loan_id=loan.id,
                schedule_version=1,
                is_original_schedule=True,
                is_current_schedule=True,
                installment_number=num,
                due_date=dt,
                scheduled_amount=amt,
                principal_paid=Decimal("0.00"),
                status="upcoming",
            )
        )
    db_session.commit()
    db_session.refresh(loan)
    return loan, admin


def test_zero_interest_monthly_schedule_exact_sum():
    sched = generate_emi_schedule(
        original_amount=Decimal("10000.00"),
        frequency="monthly",
        duration_count=10,
        first_emi_date=date(2026, 1, 5),
        recurring_day=5,
    )
    assert len(sched) == 10
    assert all(amt == Decimal("1000.00") for _, _, amt in sched)
    assert sum((amt for _, _, amt in sched), Decimal("0.00")) == Decimal("10000.00")
    assert sched[0][1] == date(2026, 1, 5)
    assert sched[1][1] == date(2026, 2, 5)
    assert sched[9][1] == date(2026, 10, 5)


def test_rounding_adjustment_on_final_installment():
    sched = generate_emi_schedule(
        original_amount=Decimal("1000.00"),
        frequency="monthly",
        duration_count=3,
        first_emi_date=date(2026, 1, 10),
        recurring_day=10,
    )
    assert sched[0][2] == Decimal("333.33")
    assert sched[1][2] == Decimal("333.33")
    assert sched[2][2] == Decimal("333.34")
    assert sum((amt for _, _, amt in sched), Decimal("0.00")) == Decimal("1000.00")


def test_weekly_installments_schedule():
    sched = generate_emi_schedule(
        original_amount=Decimal("5000.00"),
        frequency="weekly",
        duration_count=10,
        first_emi_date=date(2026, 3, 2),
        recurring_day=1,
    )
    assert len(sched) == 10
    assert sched[1][1] - sched[0][1] == timedelta(days=7)
    assert sched[9][1] - sched[0][1] == timedelta(days=63)
    assert sum((amt for _, _, amt in sched), Decimal("0.00")) == Decimal("5000.00")


def test_missed_emi_carry_forward_and_march_example(db_session):
    """Exact business example from spec:
    ₹10,000 loan, 10 monthly EMIs of ₹1,000.
    Jan: ₹1,000 paid.
    Feb: ₹1,000 missed + ₹100 fine.
    Mar: ₹1,000 pending.
    Total due through March = ₹1,000 (Feb) + ₹1,000 (Mar) + ₹100 (Feb fine) = ₹2,100.
    """
    loan, admin = _setup_loan(db_session, Decimal("10000.00"), "monthly", 10, date(2026, 1, 5))

    # Pay January installment
    record_payment_fifo(
        db_session,
        loan=loan,
        actor=admin,
        payment_date=date(2026, 1, 5),
        amount=Decimal("1000.00"),
        payment_method="upi",
    )
    db_session.commit()
    db_session.refresh(loan)

    # Move clock to March 5, 2026: Feb should be overdue, Mar pending, Jan paid
    refresh_loan_statuses(db_session, loan, today=date(2026, 3, 5))
    insts = {i.installment_number: i for i in loan.installments}
    assert insts[1].status == "paid"
    assert insts[2].status == "overdue"
    assert insts[3].status == "pending"
    assert insts[4].status == "upcoming"
    # Never deleted or auto-marked paid
    assert len(loan.installments) == 10
    assert insts[2].scheduled_amount == Decimal("1000.00")
    assert insts[2].principal_paid == Decimal("0.00")

    # Apply ₹100 fixed fine to February
    fine = InstallmentFine(
        loan_id=loan.id,
        customer_id=loan.customer_id,
        installment_id=insts[2].id,
        fine_amount=Decimal("100.00"),
        paid_amount=Decimal("0.00"),
        waived_amount=Decimal("0.00"),
        status="unpaid",
        applied_reason="Missed Feb EMI",
        applied_by_id=admin.id,
    )
    db_session.add(fine)
    db_session.commit()
    db_session.refresh(loan)

    summary = compute_loan_summary(loan, as_of=date(2026, 3, 5))
    assert summary.total_principal_paid == Decimal("1000.00")
    assert summary.principal_outstanding == Decimal("9000.00")
    assert summary.fine_outstanding == Decimal("100.00")
    assert summary.total_outstanding == Decimal("9100.00")
    # Feb missed + Mar current + Feb fine = 2100
    due_through_mar = (
        (insts[2].scheduled_amount - insts[2].principal_paid)
        + (insts[3].scheduled_amount - insts[3].principal_paid)
        + summary.fine_outstanding
    )
    assert due_through_mar == Decimal("2100.00")


def test_partial_payment_and_fifo_allocation(db_session):
    future_start = date.today() + timedelta(days=5)
    loan, admin = _setup_loan(db_session, Decimal("3000.00"), "monthly", 3, future_start)
    record_payment_fifo(
        db_session,
        loan=loan,
        actor=admin,
        payment_date=date.today(),
        amount=Decimal("1400.00"),
        payment_method="cash",
    )
    db_session.commit()
    db_session.refresh(loan)
    insts = {i.installment_number: i for i in loan.installments}
    assert insts[1].principal_paid == Decimal("1000.00")
    assert insts[1].status == "paid"
    assert insts[2].principal_paid == Decimal("400.00")
    assert insts[2].status == "partially_paid"
    assert insts[3].principal_paid == Decimal("0.00")


def test_duplicate_payment_idempotency_and_reversal(db_session):
    loan, admin = _setup_loan(db_session, Decimal("2000.00"), "monthly", 2, date(2026, 1, 1))
    txn = record_payment_fifo(
        db_session,
        loan=loan,
        actor=admin,
        payment_date=date(2026, 1, 1),
        amount=Decimal("1000.00"),
        payment_method="upi",
        idempotency_key="unique-pay-001",
    )
    db_session.commit()

    with pytest.raises(AppError, match="Duplicate payment"):
        record_payment_fifo(
            db_session,
            loan=loan,
            actor=admin,
            payment_date=date(2026, 1, 1),
            amount=Decimal("1000.00"),
            payment_method="upi",
            idempotency_key="unique-pay-001",
        )

    # Reversal creates immutable counter-entry and restores balance
    db_session.refresh(loan)
    rev = reverse_payment_entry(db_session, original_txn=txn, loan=loan, actor=admin, reason="Entered wrong receipt")
    db_session.commit()
    db_session.refresh(loan)

    assert txn.is_reversed is True
    assert rev.entry_type == "reversal"
    assert rev.amount == Decimal("-1000.00")
    summary = compute_loan_summary(loan)
    assert summary.total_principal_paid == Decimal("0.00")
    assert summary.principal_outstanding == Decimal("2000.00")


def test_excess_payment_requires_confirmation(db_session):
    loan, admin = _setup_loan(db_session, Decimal("1000.00"), "monthly", 1, date(2026, 1, 1))
    with pytest.raises(AppError, match="exceeds total due balance"):
        record_payment_fifo(
            db_session,
            loan=loan,
            actor=admin,
            payment_date=date(2026, 1, 1),
            amount=Decimal("1500.00"),
            payment_method="cash",
            confirm_excess=False,
        )

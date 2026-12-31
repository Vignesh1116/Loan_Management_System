"""Idempotent database seed script.

Creates:
- Default app settings (default fixed fine = ₹100.00)
- Administrator account (no personal name displayed anywhere)
- Realistic sample customers, 0%-interest monthly & weekly loans,
  missed/overdue EMI with fixed fine, partial payment, and completed loan
  so the dashboards look rich immediately.
"""

from datetime import date
from decimal import Decimal

from dateutil.relativedelta import relativedelta
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models.models import (
    AppSetting,
    Customer,
    FineHistory,
    Installment,
    InstallmentFine,
    Loan,
    User,
)
from app.services.audit import log_audit
from app.services.financial import (
    generate_emi_schedule,
    generate_reference,
    money,
    record_payment_fifo,
    refresh_loan_statuses,
)


def seed_database(db: Session) -> None:
    cfg = get_settings()

    # 1. Default fixed fine setting
    if not db.query(AppSetting).filter(AppSetting.key == "default_fixed_fine").first():
        db.add(
            AppSetting(
                key="default_fixed_fine",
                value=str(money(cfg.DEFAULT_FIXED_FINE)),
                description="Default fixed fine applied once per missed installment.",
            )
        )
        db.flush()

    # 2. Admin user (generic system label — no personal name)
    admin = db.query(User).filter(User.username == cfg.INITIAL_ADMIN_USERNAME.lower()).first()
    if not admin:
        admin = User(
            username=cfg.INITIAL_ADMIN_USERNAME.lower(),
            email=cfg.INITIAL_ADMIN_EMAIL.lower(),
            full_name="System Administrator",
            password_hash=hash_password(cfg.INITIAL_ADMIN_PASSWORD),
            role="admin",
            is_active=True,
            must_change_password=False,
        )
        db.add(admin)
        db.flush()
        log_audit(
            db,
            actor=admin,
            action="seed_admin",
            entity_type="user",
            entity_id=admin.id,
            description="Initialized default administrator account.",
        )

    # Only seed sample customers if none exist
    if db.query(Customer).count() > 0:
        db.commit()
        return

    today = date.today()

    def create_demo_customer(name: str, mobile: str, email: str, username: str, password: str, fine_override: Decimal | None = None) -> Customer:
        u = User(
            username=username,
            email=email,
            full_name=name,
            password_hash=hash_password(password),
            role="customer",
            is_active=True,
        )
        db.add(u)
        db.flush()
        c = Customer(
            customer_code=generate_reference("CUS"),
            user_id=u.id,
            full_name=name,
            mobile_number=mobile,
            email=email,
            default_fine_override=fine_override,
            is_active=True,
            created_by_id=admin.id,
        )
        db.add(c)
        db.flush()
        return c

    def create_demo_loan(
        customer: Customer,
        amount: Decimal,
        freq: str,
        duration: int,
        first_due: date,
        fine: Decimal,
        notes: str = "",
    ) -> Loan:
        rec_day = first_due.isoweekday() if freq == "weekly" else first_due.day
        sched = generate_emi_schedule(amount, freq, duration, first_due, rec_day)
        loan = Loan(
            loan_reference=generate_reference("LN"),
            customer_id=customer.id,
            original_amount=money(amount),
            interest_rate=Decimal("0.00"),
            frequency=freq,
            duration_count=duration,
            installment_amount=sched[0][2],
            start_date=first_due - relativedelta(months=1) if freq == "monthly" else first_due - relativedelta(days=7),
            first_emi_date=first_due,
            recurring_day=rec_day,
            fixed_fine_amount=money(fine),
            status="active",
            notes=notes,
            created_by_id=admin.id,
        )
        db.add(loan)
        db.flush()
        for num, dt, amt in sched:
            db.add(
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
        db.flush()
        db.refresh(loan)
        return loan

    # Customer 1: Demonstrates exact ₹10,000 / 10 monthly EMIs / Paid #1, Missed #2 with ₹100 fine, Pending #3
    c1 = create_demo_customer("Aarav Sharma", "9876543210", "aarav@example.com", "aarav", "Customer@123!")
    l1 = create_demo_loan(
        c1, Decimal("10000.00"), "monthly", 10, today.replace(day=5) - relativedelta(months=2), Decimal("100.00"),
        "Standard 10-month 0%-interest loan"
    )
    record_payment_fifo(
        db, loan=l1, actor=admin, payment_date=today - relativedelta(months=2),
        amount=Decimal("1000.00"), payment_method="upi", transaction_reference="UPI-DEMO-1001"
    )
    refresh_loan_statuses(db, l1, today)
    inst2 = next(i for i in l1.installments if i.installment_number == 2)
    inst2.status = "missed"
    fine1 = InstallmentFine(
        loan_id=l1.id, customer_id=c1.id, installment_id=inst2.id,
        fine_amount=Decimal("100.00"), paid_amount=Decimal("0.00"), waived_amount=Decimal("0.00"),
        status="unpaid", applied_reason="Missed monthly EMI #2", applied_by_id=admin.id,
    )
    db.add(fine1)
    db.flush()
    db.add(FineHistory(fine_id=fine1.id, action="applied", previous_amount=Decimal("0.00"), new_amount=Decimal("100.00"), reason="Missed monthly EMI #2", actor_id=admin.id))

    # Customer 2: Weekly loan with partial payment
    c2 = create_demo_customer("Priya Nair", "9876501234", "priya@example.com", "priya", "Customer@123!", fine_override=Decimal("50.00"))
    l2 = create_demo_loan(
        c2, Decimal("5000.00"), "weekly", 10, today - relativedelta(days=14), Decimal("50.00"),
        "Weekly repayment 0%-interest loan"
    )
    record_payment_fifo(
        db, loan=l2, actor=admin, payment_date=today - relativedelta(days=13),
        amount=Decimal("750.00"), payment_method="bank_transfer", transaction_reference="NEFT-DEMO-2001",
        notes="1 full + partial payment on 2nd EMI"
    )
    refresh_loan_statuses(db, l2, today)

    # Customer 3: Completed loan
    c3 = create_demo_customer("Karthik Verma", "9812345678", "karthik@example.com", "karthik", "Customer@123!")
    l3 = create_demo_loan(
        c3, Decimal("6000.00"), "monthly", 3, today - relativedelta(months=3), Decimal("100.00"),
        "Short-term completed loan"
    )
    record_payment_fifo(
        db, loan=l3, actor=admin, payment_date=today - relativedelta(months=1),
        amount=Decimal("6000.00"), payment_method="cash", notes="Settled in full"
    )
    refresh_loan_statuses(db, l3, today)

    db.commit()


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
        print("Database seeded successfully.")
    finally:
        db.close()

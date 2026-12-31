from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(160), unique=True, nullable=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="customer")  # 'admin' | 'customer'
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer_profile: Mapped[Optional["Customer"]] = relationship(
        "Customer", back_populates="user", uselist=False, foreign_keys="[Customer.user_id]"
    )


class AppSetting(Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    value: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    updated_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    default_fine_override: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="customer_profile", foreign_keys=[user_id])
    loans: Mapped[list["Loan"]] = relationship("Loan", back_populates="customer")
    statements: Mapped[list["StatementRecord"]] = relationship("StatementRecord", back_populates="customer")


class Loan(Base):
    __tablename__ = "loans"
    __table_args__ = (
        CheckConstraint("interest_rate = 0", name="ck_loans_zero_interest"),
        CheckConstraint("original_amount > 0", name="ck_loans_positive_amount"),
        CheckConstraint("duration_count > 0", name="ck_loans_positive_duration"),
        CheckConstraint("installment_amount > 0", name="ck_loans_positive_installment"),
        CheckConstraint("fixed_fine_amount >= 0", name="ck_loans_non_negative_fine"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    loan_reference: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), index=True, nullable=False)
    original_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    interest_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0.00"))
    frequency: Mapped[str] = mapped_column(String(20), nullable=False)  # 'monthly' | 'weekly'
    duration_count: Mapped[int] = mapped_column(Integer, nullable=False)  # total installments
    installment_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    first_emi_date: Mapped[date] = mapped_column(Date, nullable=False)
    recurring_day: Mapped[int] = mapped_column(Integer, nullable=False)  # 1-31 for monthly, 1-7 (Mon=1..Sun=7) for weekly
    fixed_fine_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("100.00"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    # 'active' | 'completed' | 'overdue' | 'closed' | 'cancelled'
    purpose: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer: Mapped["Customer"] = relationship("Customer", back_populates="loans")
    installments: Mapped[list["Installment"]] = relationship(
        "Installment", back_populates="loan", order_by="Installment.installment_number"
    )
    payments: Mapped[list["PaymentTransaction"]] = relationship(
        "PaymentTransaction", back_populates="loan", order_by="PaymentTransaction.payment_date"
    )
    fines: Mapped[list["InstallmentFine"]] = relationship("InstallmentFine", back_populates="loan")
    schedule_revisions: Mapped[list["ScheduleRevision"]] = relationship(
        "ScheduleRevision", back_populates="loan", order_by="ScheduleRevision.version_number"
    )


class Installment(Base):
    __tablename__ = "installments"
    __table_args__ = (
        UniqueConstraint("loan_id", "installment_number", "schedule_version", name="uq_installment_loan_num_ver"),
        CheckConstraint("scheduled_amount > 0", name="ck_installment_positive_scheduled"),
        CheckConstraint("principal_paid >= 0", name="ck_installment_non_negative_paid"),
        Index("ix_installments_due_date_status", "due_date", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    loan_id: Mapped[int] = mapped_column(ForeignKey("loans.id", ondelete="RESTRICT"), index=True, nullable=False)
    schedule_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_original_schedule: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_current_schedule: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    installment_number: Mapped[int] = mapped_column(Integer, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    scheduled_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    principal_paid: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="upcoming")
    # 'upcoming' | 'pending' | 'partially_paid' | 'paid' | 'overdue' | 'missed'
    marked_missed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    loan: Mapped["Loan"] = relationship("Loan", back_populates="installments")
    fine: Mapped[Optional["InstallmentFine"]] = relationship("InstallmentFine", back_populates="installment", uselist=False)
    allocations: Mapped[list["PaymentAllocation"]] = relationship("PaymentAllocation", back_populates="installment")


class ScheduleRevision(Base):
    """Stores admin-approved revised schedules while keeping the original schedule permanently intact."""
    __tablename__ = "schedule_revisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    loan_id: Mapped[int] = mapped_column(ForeignKey("loans.id", ondelete="RESTRICT"), index=True, nullable=False)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    approved_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    loan: Mapped["Loan"] = relationship("Loan", back_populates="schedule_revisions")


class InstallmentFine(Base):
    """At most ONE fine record per missed/overdue installment (enforced by UNIQUE installment_id)."""
    __tablename__ = "installment_fines"
    __table_args__ = (
        UniqueConstraint("installment_id", name="uq_one_fine_per_installment"),
        CheckConstraint("fine_amount >= 0", name="ck_fine_non_negative"),
        CheckConstraint("paid_amount >= 0", name="ck_fine_paid_non_negative"),
        CheckConstraint("waived_amount >= 0", name="ck_fine_waived_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    loan_id: Mapped[int] = mapped_column(ForeignKey("loans.id", ondelete="RESTRICT"), index=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), index=True, nullable=False)
    installment_id: Mapped[int] = mapped_column(ForeignKey("installments.id", ondelete="RESTRICT"), nullable=False)
    fine_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    waived_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="unpaid")
    # 'unpaid' | 'partially_paid' | 'paid' | 'waived'
    applied_reason: Mapped[str] = mapped_column(String(255), nullable=False, default="Missed/overdue installment")
    applied_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    loan: Mapped["Loan"] = relationship("Loan", back_populates="fines")
    installment: Mapped["Installment"] = relationship("Installment", back_populates="fine")
    history: Mapped[list["FineHistory"]] = relationship(
        "FineHistory", back_populates="fine", order_by="FineHistory.created_at"
    )
    allocations: Mapped[list["PaymentAllocation"]] = relationship("PaymentAllocation", back_populates="fine")


class FineHistory(Base):
    __tablename__ = "fine_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    fine_id: Mapped[int] = mapped_column(ForeignKey("installment_fines.id", ondelete="RESTRICT"), index=True, nullable=False)
    action: Mapped[str] = mapped_column(String(30), nullable=False)  # 'applied' | 'modified' | 'waived' | 'payment' | 'reversal'
    previous_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    new_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    fine: Mapped["InstallmentFine"] = relationship("InstallmentFine", back_populates="history")


class PaymentTransaction(Base):
    """Immutable financial ledger. Never delete or modify original entries; use reversal entries."""
    __tablename__ = "payment_transactions"
    __table_args__ = (
        CheckConstraint("amount != 0", name="ck_payment_nonzero_amount"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    receipt_number: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(80), unique=True, index=True, nullable=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), index=True, nullable=False)
    loan_id: Mapped[int] = mapped_column(ForeignKey("loans.id", ondelete="RESTRICT"), index=True, nullable=False)
    entry_type: Mapped[str] = mapped_column(String(20), nullable=False, default="payment")  # 'payment' | 'reversal' | 'adjustment'
    reversed_transaction_id: Mapped[Optional[int]] = mapped_column(ForeignKey("payment_transactions.id"), nullable=True)
    is_reversed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    payment_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    principal_allocated: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    fine_allocated: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    excess_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0.00"))
    payment_method: Mapped[str] = mapped_column(String(30), nullable=False)  # 'cash' | 'upi' | 'bank_transfer' | 'other'
    transaction_reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    recorded_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    loan: Mapped["Loan"] = relationship("Loan", back_populates="payments")
    allocations: Mapped[list["PaymentAllocation"]] = relationship("PaymentAllocation", back_populates="transaction")


class PaymentAllocation(Base):
    __tablename__ = "payment_allocations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    transaction_id: Mapped[int] = mapped_column(
        ForeignKey("payment_transactions.id", ondelete="RESTRICT"), index=True, nullable=False
    )
    allocation_type: Mapped[str] = mapped_column(String(20), nullable=False)  # 'principal' | 'fine'
    installment_id: Mapped[Optional[int]] = mapped_column(ForeignKey("installments.id", ondelete="RESTRICT"), nullable=True)
    fine_id: Mapped[Optional[int]] = mapped_column(ForeignKey("installment_fines.id", ondelete="RESTRICT"), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    transaction: Mapped["PaymentTransaction"] = relationship("PaymentTransaction", back_populates="allocations")
    installment: Mapped[Optional["Installment"]] = relationship("Installment", back_populates="allocations")
    fine: Mapped[Optional["InstallmentFine"]] = relationship("InstallmentFine", back_populates="allocations")


class StatementRecord(Base):
    __tablename__ = "statement_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    statement_reference: Mapped[str] = mapped_column(String(48), unique=True, index=True, nullable=False)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id", ondelete="RESTRICT"), index=True, nullable=False)
    loan_id: Mapped[int] = mapped_column(ForeignKey("loans.id", ondelete="RESTRICT"), index=True, nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="generated")
    # 'generated' | 'shared_manual' | 'sent_api' | 'delivery_confirmed' | 'delivery_failed'
    whatsapp_channel: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)  # 'cloud_api' | 'manual_wa_me'
    whatsapp_message_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    shared_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delivery_confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    share_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    generated_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer: Mapped["Customer"] = relationship("Customer", back_populates="statements")


class AuditLog(Base):
    """Immutable audit log of all important administrative actions."""
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    actor_username: Mapped[str] = mapped_column(String(80), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(20), nullable=False)
    action: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    old_values: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    new_values: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)

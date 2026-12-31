"""Initial schema for Loan Management System

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-31
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(80), nullable=False, unique=True),
        sa.Column("email", sa.String(160), nullable=True, unique=True),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="customer"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("must_change_password", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "app_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("key", sa.String(80), nullable=False, unique=True),
        sa.Column("value", sa.String(255), nullable=False),
        sa.Column("description", sa.String(255), nullable=True),
        sa.Column("updated_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("customer_code", sa.String(32), nullable=False, unique=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, unique=True),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("mobile_number", sa.String(20), nullable=False),
        sa.Column("email", sa.String(160), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("default_fine_override", sa.Numeric(14, 2), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_customers_full_name", "customers", ["full_name"])
    op.create_index("ix_customers_mobile_number", "customers", ["mobile_number"])

    op.create_table(
        "loans",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("loan_reference", sa.String(40), nullable=False, unique=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("original_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("interest_rate", sa.Numeric(5, 2), nullable=False, server_default="0.00"),
        sa.Column("frequency", sa.String(20), nullable=False),
        sa.Column("duration_count", sa.Integer(), nullable=False),
        sa.Column("installment_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("first_emi_date", sa.Date(), nullable=False),
        sa.Column("recurring_day", sa.Integer(), nullable=False),
        sa.Column("fixed_fine_amount", sa.Numeric(14, 2), nullable=False, server_default="100.00"),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("purpose", sa.String(160), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("interest_rate = 0", name="ck_loans_zero_interest"),
        sa.CheckConstraint("original_amount > 0", name="ck_loans_positive_amount"),
        sa.CheckConstraint("duration_count > 0", name="ck_loans_positive_duration"),
        sa.CheckConstraint("installment_amount > 0", name="ck_loans_positive_installment"),
        sa.CheckConstraint("fixed_fine_amount >= 0", name="ck_loans_non_negative_fine"),
    )
    op.create_index("ix_loans_customer_id", "loans", ["customer_id"])

    op.create_table(
        "installments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("loan_id", sa.Integer(), sa.ForeignKey("loans.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("schedule_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_original_schedule", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_current_schedule", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("installment_number", sa.Integer(), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("scheduled_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("principal_paid", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
        sa.Column("status", sa.String(20), nullable=False, server_default="upcoming"),
        sa.Column("marked_missed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paid_date", sa.Date(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("loan_id", "installment_number", "schedule_version", name="uq_installment_loan_num_ver"),
        sa.CheckConstraint("scheduled_amount > 0", name="ck_installment_positive_scheduled"),
        sa.CheckConstraint("principal_paid >= 0", name="ck_installment_non_negative_paid"),
    )
    op.create_index("ix_installments_due_date_status", "installments", ["due_date", "status"])

    op.create_table(
        "schedule_revisions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("loan_id", sa.Integer(), sa.ForeignKey("loans.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("snapshot_json", sa.JSON(), nullable=False),
        sa.Column("approved_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "installment_fines",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("loan_id", sa.Integer(), sa.ForeignKey("loans.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("installment_id", sa.Integer(), sa.ForeignKey("installments.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("fine_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("paid_amount", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
        sa.Column("waived_amount", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
        sa.Column("status", sa.String(20), nullable=False, server_default="unpaid"),
        sa.Column("applied_reason", sa.String(255), nullable=False),
        sa.Column("applied_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("installment_id", name="uq_one_fine_per_installment"),
        sa.CheckConstraint("fine_amount >= 0", name="ck_fine_non_negative"),
        sa.CheckConstraint("paid_amount >= 0", name="ck_fine_paid_non_negative"),
        sa.CheckConstraint("waived_amount >= 0", name="ck_fine_waived_non_negative"),
    )

    op.create_table(
        "fine_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("fine_id", sa.Integer(), sa.ForeignKey("installment_fines.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("action", sa.String(30), nullable=False),
        sa.Column("previous_amount", sa.Numeric(14, 2), nullable=True),
        sa.Column("new_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "payment_transactions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("receipt_number", sa.String(40), nullable=False, unique=True),
        sa.Column("idempotency_key", sa.String(80), nullable=True, unique=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("loan_id", sa.Integer(), sa.ForeignKey("loans.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("entry_type", sa.String(20), nullable=False, server_default="payment"),
        sa.Column("reversed_transaction_id", sa.Integer(), sa.ForeignKey("payment_transactions.id"), nullable=True),
        sa.Column("is_reversed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("payment_date", sa.Date(), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("principal_allocated", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
        sa.Column("fine_allocated", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
        sa.Column("excess_amount", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
        sa.Column("payment_method", sa.String(30), nullable=False),
        sa.Column("transaction_reference", sa.String(100), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("recorded_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount != 0", name="ck_payment_nonzero_amount"),
    )
    op.create_index("ix_payment_transactions_payment_date", "payment_transactions", ["payment_date"])

    op.create_table(
        "payment_allocations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("transaction_id", sa.Integer(), sa.ForeignKey("payment_transactions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("allocation_type", sa.String(20), nullable=False),
        sa.Column("installment_id", sa.Integer(), sa.ForeignKey("installments.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("fine_id", sa.Integer(), sa.ForeignKey("installment_fines.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "statement_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("statement_reference", sa.String(48), nullable=False, unique=True),
        sa.Column("customer_id", sa.Integer(), sa.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("loan_id", sa.Integer(), sa.ForeignKey("loans.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("file_name", sa.String(255), nullable=False),
        sa.Column("status", sa.String(30), nullable=False, server_default="generated"),
        sa.Column("whatsapp_channel", sa.String(30), nullable=True),
        sa.Column("whatsapp_message_id", sa.String(120), nullable=True),
        sa.Column("shared_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivery_confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("share_notes", sa.Text(), nullable=True),
        sa.Column("generated_by_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("actor_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("actor_username", sa.String(80), nullable=False),
        sa.Column("actor_role", sa.String(20), nullable=False),
        sa.Column("action", sa.String(60), nullable=False),
        sa.Column("entity_type", sa.String(40), nullable=False),
        sa.Column("entity_id", sa.String(64), nullable=True),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("old_values", sa.JSON(), nullable=True),
        sa.Column("new_values", sa.JSON(), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("statement_records")
    op.drop_table("payment_allocations")
    op.drop_table("payment_transactions")
    op.drop_table("fine_history")
    op.drop_table("installment_fines")
    op.drop_table("schedule_revisions")
    op.drop_table("installments")
    op.drop_table("loans")
    op.drop_table("customers")
    op.drop_table("app_settings")
    op.drop_table("users")

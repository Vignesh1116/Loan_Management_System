from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


# --- Auth ---
class LoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=4, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=4, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: Optional[str] = None
    full_name: str
    role: str
    is_active: bool
    must_change_password: bool = False
    customer_id: Optional[int] = None
    last_login_at: Optional[datetime] = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserSummary


# --- Settings ---
class SettingUpdate(BaseModel):
    default_fixed_fine: Decimal = Field(ge=Decimal("0.00"), max_digits=14, decimal_places=2)


class SettingOut(BaseModel):
    default_fixed_fine: Decimal
    currency_code: str
    currency_symbol: str
    app_name: str
    whatsapp_cloud_configured: bool


# --- Customers ---
class CustomerCreateWithLoan(BaseModel):
    # Customer & account fields
    full_name: str = Field(min_length=2, max_length=160)
    mobile_number: str = Field(min_length=8, max_length=20)
    email: Optional[str] = Field(default=None, max_length=160)
    address: Optional[str] = Field(default=None, max_length=500)
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=8, max_length=128)
    notes: Optional[str] = None

    # Optional initial loan (matches Add Customer form)
    loan_amount: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"))
    loan_start_date: Optional[date] = None
    payment_frequency: Optional[Literal["monthly", "weekly"]] = None
    installment_amount: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"))
    loan_duration: Optional[int] = Field(default=None, gt=0, le=520)
    first_emi_date: Optional[date] = None
    recurring_day: Optional[int] = Field(default=None, ge=1, le=31)
    fixed_fine_amount: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    loan_purpose: Optional[str] = Field(default=None, max_length=160)

    @field_validator("username")
    @classmethod
    def normalize_username(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("email")
    @classmethod
    def empty_email_to_none(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v.strip() == "":
            return None
        return v.strip().lower()

    @field_validator("mobile_number")
    @classmethod
    def clean_mobile(cls, v: str) -> str:
        cleaned = "".join(ch for ch in v.strip() if ch.isdigit() or ch == "+")
        if len(cleaned) < 8:
            raise ValueError("Enter a valid mobile number (at least 8 digits).")
        return cleaned


class CustomerUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    mobile_number: Optional[str] = Field(default=None, min_length=8, max_length=20)
    email: Optional[str] = Field(default=None, max_length=160)
    address: Optional[str] = Field(default=None, max_length=500)
    default_fine_override: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    notes: Optional[str] = None
    is_active: Optional[bool] = None
    reset_password: Optional[str] = Field(default=None, min_length=8, max_length=128)


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_code: str
    user_id: int
    username: str
    full_name: str
    mobile_number: str
    email: Optional[str] = None
    address: Optional[str] = None
    default_fine_override: Optional[Decimal] = None
    notes: Optional[str] = None
    is_active: bool
    created_at: datetime
    active_loans_count: int = 0
    total_loan_amount: Decimal = Decimal("0.00")
    total_principal_paid: Decimal = Decimal("0.00")
    principal_outstanding: Decimal = Decimal("0.00")
    fine_outstanding: Decimal = Decimal("0.00")
    total_outstanding: Decimal = Decimal("0.00")
    overdue_installments_count: int = 0


# --- Loans ---
class LoanCreate(BaseModel):
    customer_id: int
    original_amount: Decimal = Field(gt=Decimal("0.00"))
    frequency: Literal["monthly", "weekly"]
    duration_count: int = Field(gt=0, le=520)
    installment_amount: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"))
    start_date: date
    first_emi_date: date
    recurring_day: int = Field(ge=1, le=31)
    fixed_fine_amount: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    interest_rate: Decimal = Field(default=Decimal("0.00"))
    purpose: Optional[str] = Field(default=None, max_length=160)
    notes: Optional[str] = None

    @field_validator("interest_rate")
    @classmethod
    def enforce_zero_interest(cls, v: Decimal) -> Decimal:
        if v != Decimal("0.00"):
            raise ValueError("Interest rate must always be 0%. This system does not charge interest.")
        return Decimal("0.00")


class LoanUpdateStatus(BaseModel):
    status: Literal["active", "completed", "overdue", "closed", "cancelled"]
    reason: str = Field(min_length=3, max_length=500)


class RevisedInstallmentItem(BaseModel):
    installment_number: int = Field(gt=0)
    due_date: date
    scheduled_amount: Decimal = Field(gt=Decimal("0.00"))


class ReviseScheduleRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)
    installments: list[RevisedInstallmentItem] = Field(min_length=1)


# --- Installments ---
class InstallmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    loan_id: int
    loan_reference: Optional[str] = None
    customer_id: Optional[int] = None
    customer_name: Optional[str] = None
    schedule_version: int
    is_original_schedule: bool
    is_current_schedule: bool
    installment_number: int
    due_date: date
    scheduled_amount: Decimal
    principal_paid: Decimal
    remaining_amount: Decimal
    fine_amount: Decimal = Decimal("0.00")
    fine_paid: Decimal = Decimal("0.00")
    fine_waived: Decimal = Decimal("0.00")
    fine_outstanding: Decimal = Decimal("0.00")
    fine_status: Optional[str] = None
    fine_id: Optional[int] = None
    status: str
    paid_date: Optional[date] = None
    notes: Optional[str] = None


class LoanOut(BaseModel):
    id: int
    loan_reference: str
    customer_id: int
    customer_name: str
    customer_code: str
    customer_mobile: str
    original_amount: Decimal
    interest_rate: Decimal
    frequency: str
    duration_count: int
    installment_amount: Decimal
    start_date: date
    first_emi_date: date
    recurring_day: int
    fixed_fine_amount: Decimal
    status: str
    purpose: Optional[str] = None
    notes: Optional[str] = None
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
    next_due_date: Optional[date] = None
    next_due_amount: Optional[Decimal] = None
    created_at: datetime


# --- Fines ---
class ApplyFineRequest(BaseModel):
    installment_id: int
    fine_amount: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"))
    reason: str = Field(default="Missed/overdue installment", min_length=3, max_length=255)


class ModifyFineRequest(BaseModel):
    new_amount: Decimal = Field(ge=Decimal("0.00"))
    reason: str = Field(min_length=3, max_length=500)


class WaiveFineRequest(BaseModel):
    waive_amount: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"))
    reason: str = Field(min_length=3, max_length=500)


class FineHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fine_id: int
    action: str
    previous_amount: Optional[Decimal] = None
    new_amount: Decimal
    reason: str
    actor_username: Optional[str] = None
    created_at: datetime


class FineOut(BaseModel):
    id: int
    loan_id: int
    loan_reference: str
    customer_id: int
    customer_name: str
    installment_id: int
    installment_number: int
    installment_due_date: date
    fine_amount: Decimal
    paid_amount: Decimal
    waived_amount: Decimal
    outstanding_amount: Decimal
    status: str
    applied_reason: str
    applied_at: datetime
    history: list[FineHistoryOut] = []


# --- Payments ---
class PaymentCreate(BaseModel):
    customer_id: int
    loan_id: int
    payment_date: date
    amount: Decimal = Field(gt=Decimal("0.00"))
    payment_method: Literal["cash", "upi", "bank_transfer", "other"]
    transaction_reference: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = None
    confirm_excess: bool = False
    idempotency_key: Optional[str] = Field(default=None, max_length=80)


class PaymentReverseRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class PaymentAllocationOut(BaseModel):
    allocation_type: str
    installment_id: Optional[int] = None
    installment_number: Optional[int] = None
    fine_id: Optional[int] = None
    amount: Decimal


class PaymentOut(BaseModel):
    id: int
    receipt_number: str
    customer_id: int
    customer_name: str
    loan_id: int
    loan_reference: str
    entry_type: str
    reversed_transaction_id: Optional[int] = None
    is_reversed: bool
    payment_date: date
    amount: Decimal
    principal_allocated: Decimal
    fine_allocated: Decimal
    excess_amount: Decimal
    payment_method: str
    transaction_reference: Optional[str] = None
    notes: Optional[str] = None
    recorded_by_username: Optional[str] = None
    created_at: datetime
    allocations: list[PaymentAllocationOut] = []


# --- Statements & WhatsApp ---
class GenerateStatementRequest(BaseModel):
    customer_id: int
    loan_id: int


class ShareStatementRequest(BaseModel):
    channel: Literal["auto", "cloud_api", "manual_wa_me"] = "auto"
    notes: Optional[str] = None


class ConfirmDeliveryRequest(BaseModel):
    status: Literal["shared_manual", "delivery_confirmed", "delivery_failed"]
    notes: Optional[str] = None


class StatementOut(BaseModel):
    id: int
    statement_reference: str
    customer_id: int
    customer_name: str
    customer_mobile: str
    loan_id: int
    loan_reference: str
    file_name: str
    status: str
    whatsapp_channel: Optional[str] = None
    whatsapp_message_id: Optional[str] = None
    shared_at: Optional[datetime] = None
    delivery_confirmed_at: Optional[datetime] = None
    share_notes: Optional[str] = None
    generated_at: datetime
    whatsapp_url: Optional[str] = None


# --- Audit ---
class AuditLogOut(BaseModel):
    id: int
    actor_id: Optional[int] = None
    actor_username: str
    actor_role: str
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    description: str
    old_values: Optional[dict[str, Any]] = None
    new_values: Optional[dict[str, Any]] = None
    ip_address: Optional[str] = None
    created_at: datetime

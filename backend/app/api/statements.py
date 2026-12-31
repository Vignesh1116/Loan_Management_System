from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_client_ip, get_current_user, require_admin
from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.models.models import Customer, Installment, Loan, StatementRecord, User
from app.schemas.schemas import (
    ConfirmDeliveryRequest,
    GenerateStatementRequest,
    ShareStatementRequest,
    StatementOut,
)
from app.services.audit import log_audit
from app.services.financial import compute_loan_summary, generate_reference
from app.services.pdf_service import generate_customer_statement_pdf
from app.services.whatsapp_service import build_manual_whatsapp_url, send_via_whatsapp_cloud_api

router = APIRouter(prefix="/statements", tags=["Statements"])


def _serialize_statement(record: StatementRecord, loan: Optional[Loan] = None) -> StatementOut:
    customer = record.customer
    loan_obj = loan
    wa_url = None
    if customer and loan_obj:
        summary = compute_loan_summary(loan_obj)
        wa_url = build_manual_whatsapp_url(
            mobile_number=customer.mobile_number,
            customer_name=customer.full_name,
            loan_reference=loan_obj.loan_reference,
            statement_reference=record.statement_reference,
            total_outstanding=f"{summary.total_outstanding:,.2f}",
        )
    return StatementOut(
        id=record.id,
        statement_reference=record.statement_reference,
        customer_id=record.customer_id,
        customer_name=customer.full_name if customer else "",
        customer_mobile=customer.mobile_number if customer else "",
        loan_id=record.loan_id,
        loan_reference=loan_obj.loan_reference if loan_obj else "",
        file_name=record.file_name,
        status=record.status,
        whatsapp_channel=record.whatsapp_channel,
        whatsapp_message_id=record.whatsapp_message_id,
        shared_at=record.shared_at,
        delivery_confirmed_at=record.delivery_confirmed_at,
        share_notes=record.share_notes,
        generated_at=record.generated_at,
        whatsapp_url=wa_url,
    )


@router.get("", response_model=list[StatementOut])
def list_statements(
    customer_id: Optional[int] = Query(default=None),
    loan_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(StatementRecord).options(joinedload(StatementRecord.customer))
    if current_user.role == "customer":
        cust = db.query(Customer).filter(Customer.user_id == current_user.id).first()
        if not cust:
            return []
        if customer_id is not None and customer_id != cust.id:
            raise HTTPException(status_code=403, detail="Access denied.")
        query = query.filter(StatementRecord.customer_id == cust.id)
    elif customer_id is not None:
        query = query.filter(StatementRecord.customer_id == customer_id)

    if loan_id is not None:
        query = query.filter(StatementRecord.loan_id == loan_id)

    records = query.order_by(StatementRecord.generated_at.desc()).all()
    loans_map = {
        l.id: l
        for l in db.query(Loan)
        .options(joinedload(Loan.installments), joinedload(Loan.fines))
        .filter(Loan.id.in_([r.loan_id for r in records] or [-1]))
        .all()
    }
    return [_serialize_statement(r, loans_map.get(r.loan_id)) for r in records]


@router.post("/generate", response_model=StatementOut, status_code=status.HTTP_201_CREATED)
def generate_statement(
    payload: GenerateStatementRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Customers can generate/download ONLY their own statement; admins can generate for any customer
    if current_user.role == "customer":
        own = db.query(Customer).filter(Customer.user_id == current_user.id).first()
        if not own or own.id != payload.customer_id:
            raise HTTPException(status_code=403, detail="Access denied. You can only generate your own statement.")

    loan = (
        db.query(Loan)
        .options(
            joinedload(Loan.customer),
            joinedload(Loan.installments).joinedload(Installment.fine),
            joinedload(Loan.fines),
            joinedload(Loan.payments),
        )
        .filter(Loan.id == payload.loan_id)
        .first()
    )
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found.")
    if loan.customer_id != payload.customer_id:
        raise AppError("Loan does not belong to the specified customer.")

    customer = loan.customer
    summary = compute_loan_summary(loan)
    ref = generate_reference("STM")
    file_path, file_name = generate_customer_statement_pdf(
        statement_reference=ref,
        customer=customer,
        loan=loan,
        summary=summary,
    )

    record = StatementRecord(
        statement_reference=ref,
        customer_id=customer.id,
        loan_id=loan.id,
        file_path=file_path,
        file_name=file_name,
        status="generated",
        generated_by_id=current_user.id,
    )
    db.add(record)
    db.flush()

    log_audit(
        db,
        actor=current_user,
        action="generate_statement",
        entity_type="statement",
        entity_id=record.id,
        description=f"Generated individual PDF statement {ref} for customer '{customer.full_name}' (loan {loan.loan_reference}).",
        new_values={
            "statement_reference": ref,
            "customer_id": customer.id,
            "loan_reference": loan.loan_reference,
            "total_outstanding": str(summary.total_outstanding),
        },
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(record)
    return _serialize_statement(record, loan)


@router.get("/{statement_id}/download")
def download_statement(
    statement_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record = db.query(StatementRecord).filter(StatementRecord.id == statement_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Statement not found.")

    if current_user.role != "admin":
        cust = db.query(Customer).filter(Customer.user_id == current_user.id).first()
        if not cust or cust.id != record.customer_id:
            raise HTTPException(status_code=403, detail="Access denied. Cannot download another customer's statement.")

    path = Path(record.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="PDF file no longer exists on disk. Please regenerate.")

    return FileResponse(
        path=str(path),
        media_type="application/pdf",
        filename=record.file_name,
    )


@router.post("/{statement_id}/share-whatsapp", response_model=StatementOut)
def share_statement_whatsapp(
    statement_id: int,
    payload: ShareStatementRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    record = (
        db.query(StatementRecord)
        .options(joinedload(StatementRecord.customer))
        .filter(StatementRecord.id == statement_id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Statement not found.")

    loan = (
        db.query(Loan)
        .options(joinedload(Loan.installments), joinedload(Loan.fines))
        .filter(Loan.id == record.loan_id)
        .first()
    )
    if not loan:
        raise HTTPException(status_code=404, detail="Loan not found.")

    customer = record.customer
    summary = compute_loan_summary(loan)
    cfg = get_settings()

    use_cloud = payload.channel == "cloud_api" or (payload.channel == "auto" and cfg.whatsapp_cloud_configured)
    now = datetime.now(timezone.utc)

    if use_cloud:
        message = (
            f"Hello {customer.full_name},\n\n"
            f"Your Transaction Statement is ready.\n"
            f"Account Reference: {loan.loan_reference}\n"
            f"Statement Reference: {record.statement_reference}\n"
            f"Total Principal Paid: ₹{summary.total_principal_paid:,.2f}\n"
            f"Principal Outstanding: ₹{summary.principal_outstanding:,.2f}\n"
            f"Fine Outstanding: ₹{summary.fine_outstanding:,.2f}\n"
            f"Total Outstanding: ₹{summary.total_outstanding:,.2f}"
        )
        ok, msg_id, err = send_via_whatsapp_cloud_api(mobile_number=customer.mobile_number, message_text=message)
        if ok:
            record.whatsapp_channel = "cloud_api"
            record.whatsapp_message_id = msg_id
            record.status = "sent_api"
            record.shared_at = now
            record.share_notes = payload.notes or "Dispatched via WhatsApp Business Cloud API (awaiting delivery confirmation)."
        else:
            record.whatsapp_channel = "cloud_api"
            record.status = "delivery_failed"
            record.share_notes = f"Cloud API failed: {err}"
            raise AppError(f"WhatsApp Cloud API delivery failed: {err}", status_code=502)
    else:
        record.whatsapp_channel = "manual_wa_me"
        record.status = "shared_manual"
        record.shared_at = now
        record.share_notes = payload.notes or "Opened manual WhatsApp share link. Attach downloaded PDF manually. Delivery not yet confirmed."

    log_audit(
        db,
        actor=admin,
        action="share_statement_whatsapp",
        entity_type="statement",
        entity_id=record.id,
        description=f"Initiated WhatsApp share ({record.whatsapp_channel}) for statement {record.statement_reference} to {customer.mobile_number}.",
        new_values={"status": record.status, "channel": record.whatsapp_channel},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(record)
    return _serialize_statement(record, loan)


@router.patch("/{statement_id}/delivery-status", response_model=StatementOut)
def update_delivery_status(
    statement_id: int,
    payload: ConfirmDeliveryRequest,
    request: Request,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    record = (
        db.query(StatementRecord)
        .options(joinedload(StatementRecord.customer))
        .filter(StatementRecord.id == statement_id)
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="Statement not found.")

    old_status = record.status
    record.status = payload.status
    if payload.status == "delivery_confirmed":
        record.delivery_confirmed_at = datetime.now(timezone.utc)
    if payload.notes:
        record.share_notes = payload.notes

    log_audit(
        db,
        actor=admin,
        action="update_statement_delivery",
        entity_type="statement",
        entity_id=record.id,
        description=f"Updated statement {record.statement_reference} delivery status from '{old_status}' to '{payload.status}'.",
        old_values={"status": old_status},
        new_values={"status": payload.status, "notes": payload.notes},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(record)
    loan = (
        db.query(Loan)
        .options(joinedload(Loan.installments), joinedload(Loan.fines))
        .filter(Loan.id == record.loan_id)
        .first()
    )
    return _serialize_statement(record, loan)

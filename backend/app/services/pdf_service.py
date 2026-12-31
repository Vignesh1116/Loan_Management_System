from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.config import get_settings
from app.models.models import Customer, Loan
from app.services.financial import LoanSummary, money

PRIMARY = colors.HexColor("#0F2942")
ACCENT = colors.HexColor("#0EA5A4")
MUTED = colors.HexColor("#64748B")
LIGHT_BG = colors.HexColor("#F1F5F9")
BORDER = colors.HexColor("#CBD5E1")
DANGER = colors.HexColor("#B91C1C")
SUCCESS = colors.HexColor("#047857")


def _fmt_inr(val: Decimal | int | str) -> str:
    d = money(val)
    return f"Rs. {d:,.2f}"


def generate_customer_statement_pdf(
    *,
    statement_reference: str,
    customer: Customer,
    loan: Loan,
    summary: LoanSummary,
) -> tuple[str, str]:
    """Generate a professional individual customer loan PDF statement.

    Returns (absolute_file_path, file_name).
    """
    settings = get_settings()
    safe_ref = statement_reference.replace("/", "_")
    file_name = f"Statement_{customer.customer_code}_{loan.loan_reference}_{safe_ref}.pdf"
    file_path = settings.statements_path / file_name

    doc = SimpleDocTemplate(
        str(file_path),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=f"Transaction Statement - {statement_reference}",
        author="Transaction Statement",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleStyle", parent=styles["Heading1"], fontSize=17, textColor=PRIMARY, spaceAfter=2, leading=20
    )
    subtitle_style = ParagraphStyle(
        "SubTitle", parent=styles["Normal"], fontSize=8.5, textColor=MUTED, spaceAfter=4
    )
    section_style = ParagraphStyle(
        "Section", parent=styles["Heading2"], fontSize=10.5, textColor=PRIMARY, spaceBefore=12, spaceAfter=5
    )
    normal = ParagraphStyle("Norm", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#1E293B"))
    small_muted = ParagraphStyle("SmallMuted", parent=styles["Normal"], fontSize=7.5, textColor=MUTED, leading=10)

    generated_at = datetime.now(timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    elements: list[Any] = []

    # Clean, bank-grade header (no app name)
    header_data = [
        [
            Paragraph(
                f"<b>TRANSACTION STATEMENT</b><br/>"
                f"<font size=8.5 color='#64748B'>Individual Account &amp; Repayment Summary</font>",
                title_style,
            ),
            Paragraph(
                f"<font size=8 color='#475569'><b>Statement Ref:</b> {statement_reference}<br/>"
                f"<b>Generated:</b> {generated_at}</font>",
                ParagraphStyle("RightHdr", parent=normal, alignment=2, leading=12),
            ),
        ]
    ]
    hdr_table = Table(header_data, colWidths=[112 * mm, 70 * mm])
    hdr_table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    elements.append(hdr_table)
    elements.append(HRFlowable(width="100%", thickness=1.5, color=ACCENT, spaceBefore=4, spaceAfter=8))

    # Prominent Account Settlement / Overdue Status Banner
    is_fully_paid = (
        summary.total_outstanding == Decimal("0.00")
        and summary.total_principal_paid >= summary.original_amount
    )
    if is_fully_paid:
        banner_text = (
            "<b>STATUS: FULLY PAID</b> &nbsp;&nbsp;|&nbsp;&nbsp; "
            "All installments and applicable dues have been settled in full. Outstanding Balance: <b>Rs. 0.00</b>"
        )
        banner_bg = colors.HexColor("#ECFDF5")
        banner_border = SUCCESS
        banner_color = SUCCESS
    elif summary.overdue_installments_count > 0 or summary.fine_outstanding > Decimal("0.00"):
        banner_text = (
            f"<b>PAYMENT OVERDUE</b> &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"Overdue Installments: <b>{summary.overdue_installments_count}</b> &nbsp;|&nbsp; "
            f"Fine Outstanding: <b>{_fmt_inr(summary.fine_outstanding)}</b> &nbsp;|&nbsp; "
            f"Total Outstanding: <b>{_fmt_inr(summary.total_outstanding)}</b>"
        )
        banner_bg = colors.HexColor("#FEF2F2")
        banner_border = DANGER
        banner_color = DANGER
    else:
        banner_text = (
            f"<b>STATUS: ACTIVE</b> &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"Remaining Balance: <b>{_fmt_inr(summary.total_outstanding)}</b>"
        )
        banner_bg = LIGHT_BG
        banner_border = ACCENT
        banner_color = PRIMARY

    banner_tbl = Table(
        [[Paragraph(banner_text, ParagraphStyle("Banner", parent=normal, fontSize=8.5, textColor=banner_color))]],
        colWidths=[182 * mm],
    )
    banner_tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), banner_bg),
            ("BOX", (0, 0), (-1, -1), 0.8, banner_border),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    elements.append(banner_tbl)
    elements.append(Spacer(1, 8))

    # Customer & Loan details grid
    info_data = [
        ["Customer Name", customer.full_name, "Loan Reference", loan.loan_reference],
        ["Customer Code", customer.customer_code, "Loan Purpose", loan.purpose or "—"],
        ["Mobile Number", customer.mobile_number, "Loan Amount", _fmt_inr(loan.original_amount)],
        ["Email", customer.email or "—", "Interest Rate", "0.00% (No Interest)"],
        ["Frequency", loan.frequency.title(), "Start Date", loan.start_date.strftime("%d %b %Y")],
        ["Installment Amount", _fmt_inr(loan.installment_amount), "Total Installments", str(loan.duration_count)],
        ["Account Status", "FULLY PAID" if is_fully_paid else loan.status.title(), "Fine Rate (per miss)", _fmt_inr(loan.fixed_fine_amount)],
    ]
    info_table = Table(info_data, colWidths=[34 * mm, 57 * mm, 34 * mm, 57 * mm])
    info_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),
            ("BACKGROUND", (2, 0), (2, -1), LIGHT_BG),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.2),
            ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1E293B")),
            ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    elements.append(info_table)
    elements.append(Spacer(1, 8))

    # Financial Summary cards
    sum_data = [
        ["Original Principal", "Total Principal Paid", "Principal Outstanding", "Fine Outstanding", "TOTAL OUTSTANDING"],
        [
            _fmt_inr(summary.original_amount),
            _fmt_inr(summary.total_principal_paid),
            _fmt_inr(summary.principal_outstanding),
            _fmt_inr(summary.fine_outstanding),
            _fmt_inr(summary.total_outstanding),
        ],
    ]
    sum_table = Table(sum_data, colWidths=[36.4 * mm] * 5)
    sum_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 7.5),
            ("BACKGROUND", (0, 1), (-2, 1), LIGHT_BG),
            ("BACKGROUND", (-1, 1), (-1, 1), colors.HexColor("#FEF2F2") if summary.total_outstanding > 0 else colors.HexColor("#ECFDF5")),
            ("TEXTCOLOR", (-1, 1), (-1, 1), DANGER if summary.total_outstanding > 0 else SUCCESS),
            ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 1), (-1, 1), 9.5),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    elements.append(sum_table)

    # Installment Schedule Table
    elements.append(Paragraph("Installment Schedule (0% Interest Principal)", section_style))
    sched_rows = [["#", "Due Date", "Scheduled", "Paid", "Remaining", "Fine", "Status", "Payment Date"]]
    current_insts = sorted(
        [i for i in loan.installments if i.is_current_schedule],
        key=lambda x: x.installment_number,
    )
    for inst in current_insts:
        rem = max(Decimal("0.00"), money(inst.scheduled_amount) - money(inst.principal_paid))
        fine_net = Decimal("0.00")
        if inst.fine:
            fine_net = max(
                Decimal("0.00"),
                money(inst.fine.fine_amount) - money(inst.fine.waived_amount),
            )
        sched_rows.append([
            str(inst.installment_number),
            inst.due_date.strftime("%d %b %Y"),
            _fmt_inr(inst.scheduled_amount),
            _fmt_inr(inst.principal_paid),
            _fmt_inr(rem),
            _fmt_inr(fine_net) if fine_net > 0 else "—",
            inst.status.replace("_", " ").title(),
            inst.paid_date.strftime("%d %b %Y") if inst.paid_date else "—",
        ])

    sched_table = Table(
        sched_rows,
        colWidths=[9 * mm, 24 * mm, 25 * mm, 25 * mm, 25 * mm, 22 * mm, 26 * mm, 26 * mm],
        repeatRows=1,
    )
    sched_style = [
        ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (2, 1), (5, -1), "RIGHT"),
        ("ALIGN", (6, 0), (7, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]
    for r_idx, inst in enumerate(current_insts, start=1):
        if r_idx % 2 == 0:
            sched_style.append(("BACKGROUND", (0, r_idx), (-1, r_idx), colors.HexColor("#F8FAFC")))
        if inst.status in ("overdue", "missed"):
            sched_style.append(("TEXTCOLOR", (6, r_idx), (6, r_idx), DANGER))
        elif inst.status == "paid":
            sched_style.append(("TEXTCOLOR", (6, r_idx), (6, r_idx), SUCCESS))
    sched_table.setStyle(TableStyle(sched_style))
    elements.append(sched_table)

    # Fine Details Section
    if loan.fines:
        elements.append(Paragraph("Fixed Fine Details (Separate from Principal)", section_style))
        fine_rows = [["Inst #", "Fine Amount", "Paid", "Waived", "Outstanding", "Status", "Reason"]]
        for fine in sorted(loan.fines, key=lambda x: x.applied_at):
            inst_num = fine.installment.installment_number if fine.installment else fine.installment_id
            out_amt = max(Decimal("0.00"), money(fine.fine_amount) - money(fine.paid_amount) - money(fine.waived_amount))
            fine_rows.append([
                f"#{inst_num}",
                _fmt_inr(fine.fine_amount),
                _fmt_inr(fine.paid_amount),
                _fmt_inr(fine.waived_amount),
                _fmt_inr(out_amt),
                fine.status.replace("_", " ").title(),
                (fine.applied_reason or "")[:35],
            ])
        fine_table = Table(fine_rows, colWidths=[14 * mm, 24 * mm, 24 * mm, 24 * mm, 25 * mm, 25 * mm, 46 * mm], repeatRows=1)
        fine_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.6),
                ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
                ("ALIGN", (1, 1), (4, -1), "RIGHT"),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ])
        )
        elements.append(fine_table)

    # Payment Ledger Section
    elements.append(Paragraph("Payment Transaction History", section_style))
    txns = sorted(loan.payments, key=lambda x: (x.payment_date, x.id))
    if txns:
        pay_rows = [["Receipt", "Date", "Type", "Method", "Principal", "Fine", "Total"]]
        for txn in txns:
            pay_rows.append([
                txn.receipt_number,
                txn.payment_date.strftime("%d %b %Y"),
                txn.entry_type.title(),
                txn.payment_method.replace("_", " ").title(),
                _fmt_inr(txn.principal_allocated),
                _fmt_inr(txn.fine_allocated),
                _fmt_inr(txn.amount),
            ])
        pay_table = Table(pay_rows, colWidths=[36 * mm, 24 * mm, 20 * mm, 26 * mm, 25 * mm, 24 * mm, 27 * mm], repeatRows=1)
        pay_table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7.6),
                ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
                ("ALIGN", (4, 1), (6, -1), "RIGHT"),
                ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ])
        )
        elements.append(pay_table)
    else:
        elements.append(Paragraph("No payment transactions recorded yet.", normal))

    # Totals & Footer note
    elements.append(Spacer(1, 10))
    elements.append(HRFlowable(width="100%", thickness=0.6, color=BORDER, spaceAfter=6))
    elements.append(
        Paragraph(
            f"<b>Summary Totals:</b> Total Principal Paid: {_fmt_inr(summary.total_principal_paid)} | "
            f"Total Fines Charged: {_fmt_inr(summary.total_fines_charged)} | "
            f"Fines Paid: {_fmt_inr(summary.total_fines_paid)} | "
            f"Fines Waived: {_fmt_inr(summary.total_fines_waived)} | "
            f"Total Collected: {_fmt_inr(summary.total_collected)}",
            small_muted,
        )
    )
    elements.append(Spacer(1, 4))
    elements.append(
        Paragraph(
            "This is a computer-generated Transaction Statement. "
            "Interest rate: 0.00%. Fixed fines (if applicable) are tracked separately from principal. "
            "Confidential: intended solely for the named account holder.",
            small_muted,
        )
    )

    doc.build(elements)
    return str(Path(file_path).resolve()), file_name


def generate_report_pdf(title: str, headers: list[str], rows: list[list[str]], subtitle: str = "") -> bytes:
    """Generate a landscape PDF report in memory for exports."""
    import io

    buffer = io.BytesIO()
    settings = get_settings()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
        title=f"Transaction Statement - {title}",
        author="Transaction Statement",
    )
    styles = getSampleStyleSheet()
    elements: list[Any] = [
        Paragraph(f"<b>TRANSACTION STATEMENT</b> — {title}", styles["Heading2"]),
        Paragraph(
            f"{subtitle} | Generated: {datetime.now(timezone.utc).strftime('%d %b %Y, %H:%M UTC')}",
            ParagraphStyle("Sub", parent=styles["Normal"], fontSize=8, textColor=MUTED),
        ),
        Spacer(1, 6),
    ]

    data = [headers] + rows if rows else [headers, ["No records found"] + [""] * (len(headers) - 1)]
    col_width = (273 * mm) / max(len(headers), 1)
    tbl = Table(data, colWidths=[col_width] * len(headers), repeatRows=1)
    tbl.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ])
    )
    elements.append(tbl)
    doc.build(elements)
    return buffer.getvalue()

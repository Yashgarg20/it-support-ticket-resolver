"""
pdf_export.py
-------------
Generates a PDF summary of a ticket using ReportLab.
Returns the PDF as bytes so the API can stream it to the browser.
"""

from io import BytesIO
from datetime import datetime

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
)


def build_ticket_pdf(ticket: dict) -> bytes:
    """
    Build a PDF for one ticket.

    'ticket' is a dict with: id, subject, body, status, category, priority,
    created_at, sla_due_at, resolution (any may be missing/None).
    Returns the PDF file as bytes.
    """
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleCustom", parent=styles["Title"], fontSize=18, spaceAfter=4
    )
    label_style = ParagraphStyle(
        "Label", parent=styles["Normal"], fontSize=10, textColor=colors.grey
    )
    body_style = styles["Normal"]
    heading_style = ParagraphStyle(
        "Heading", parent=styles["Heading2"], fontSize=13, spaceBefore=12
    )

    elements = []

    # --- Title ---
    elements.append(Paragraph(f"Support Ticket #{ticket.get('id', '-')}", title_style))
    elements.append(Paragraph("IT Support Ticket Resolver", label_style))
    elements.append(Spacer(1, 10))

    # --- Details table ---
    def val(x):
        return str(x) if x not in (None, "") else "-"

    details = [
        ["Subject", val(ticket.get("subject"))],
        ["Category", val(ticket.get("category"))],
        ["Priority", val(ticket.get("priority"))],
        ["Status", val(ticket.get("status"))],
        ["Created", val(ticket.get("created_at"))],
        ["SLA deadline", val(ticket.get("sla_due_at"))],
    ]
    table = Table(details, colWidths=[40 * mm, 120 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f3f4f6")),
        ("TEXTCOLOR", (0, 0), (0, -1), colors.HexColor("#374151")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#e5e7eb")),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    elements.append(table)

    # --- Description ---
    elements.append(Paragraph("Description", heading_style))
    elements.append(Paragraph(val(ticket.get("body")), body_style))

    # --- Resolution ---
    elements.append(Paragraph("Resolution", heading_style))
    resolution = ticket.get("resolution")
    if resolution:
        # Preserve line breaks by replacing newlines with <br/>.
        elements.append(Paragraph(resolution.replace("\n", "<br/>"), body_style))
    else:
        elements.append(Paragraph(
            "<i>This ticket has not been resolved yet.</i>", body_style
        ))

    # --- Footer ---
    elements.append(Spacer(1, 20))
    elements.append(Paragraph(
        f"Generated on {datetime.now().strftime('%d %b %Y, %H:%M')}",
        label_style,
    ))

    doc.build(elements)
    buffer.seek(0)
    return buffer.read()
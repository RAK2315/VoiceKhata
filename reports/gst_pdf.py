"""
GST Summary PDF generator using ReportLab.
Produces a clean one-page monthly GST summary.
"""
import io
from datetime import date

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph,
    Spacer, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_RIGHT

# Brand colors
NAVY    = colors.HexColor("#0D1B2A")
SAFFRON = colors.HexColor("#F4A225")
MINT    = colors.HexColor("#00C9A7")
LIGHT   = colors.HexColor("#F0F4F8")
GRAY    = colors.HexColor("#8EA4B8")

GST_RATES = {
    "food_sales": 5, "beverage_sales": 5, "vegetable_sales": 0,
    "raw_material": 5, "utility": 18, "labour": 18,
    "transport": 5, "rent": 18, "equipment": 18,
    "other_expense": 5, "other_income": 5,
}


def generate_gst_pdf(entries: list[dict], vendor_name: str,
                     year: int, month: int) -> bytes:
    """
    Generate GST summary PDF.
    Returns bytes of the PDF (ready for Streamlit download_button).
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm,
        topMargin=1.5*cm, bottomMargin=2*cm
    )

    styles = getSampleStyleSheet()
    story = []

    # ── Header ─────────────────────────────────────────────────────────────
    title_style = ParagraphStyle(
        "Title", fontName="Helvetica-Bold", fontSize=20,
        textColor=NAVY, spaceAfter=4, alignment=TA_CENTER
    )
    sub_style = ParagraphStyle(
        "Sub", fontName="Helvetica", fontSize=11,
        textColor=GRAY, spaceAfter=2, alignment=TA_CENTER
    )
    story.append(Paragraph("VoiceKhata", title_style))
    month_name = date(year, month, 1).strftime("%B %Y")
    story.append(Paragraph(f"GST Summary — {month_name}", sub_style))
    story.append(Paragraph(f"Vendor: {vendor_name}", sub_style))
    story.append(HRFlowable(width="100%", thickness=2, color=SAFFRON, spaceAfter=12))

    # ── Filter entries for this month ──────────────────────────────────────
    prefix = f"{year}-{month:02d}"
    month_entries = [e for e in entries if e.get("date", "").startswith(prefix)]

    if not month_entries:
        story.append(Paragraph("No entries found for this month.", styles["Normal"]))
        doc.build(story)
        return buf.getvalue()

    income_entries  = [e for e in month_entries if e["type"] == "income"]
    expense_entries = [e for e in month_entries if e["type"] == "expense"]

    total_income  = sum(e["amount"] for e in income_entries)
    total_expense = sum(e["amount"] for e in expense_entries)
    net_profit    = total_income - total_expense

    # ── Summary boxes ──────────────────────────────────────────────────────
    summary_data = [
        ["Total Income", "Total Expense", "Net Profit"],
        [f"₹{total_income:,.0f}", f"₹{total_expense:,.0f}", f"₹{net_profit:,.0f}"],
    ]
    summary_table = Table(summary_data, colWidths=[5.5*cm, 5.5*cm, 5.5*cm])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND",  (0,0), (-1,0), NAVY),
        ("TEXTCOLOR",   (0,0), (-1,0), colors.white),
        ("FONTNAME",    (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE",    (0,0), (-1,0), 11),
        ("BACKGROUND",  (0,1), (0,1),  colors.HexColor("#E8F8F5")),
        ("BACKGROUND",  (1,1), (1,1),  colors.HexColor("#FFF3E0")),
        ("BACKGROUND",  (2,1), (2,1),  LIGHT if net_profit >= 0 else colors.HexColor("#FFE0E0")),
        ("TEXTCOLOR",   (2,1), (2,1),  MINT if net_profit >= 0 else colors.HexColor("#E05C5C")),
        ("FONTNAME",    (0,1), (-1,1), "Helvetica-Bold"),
        ("FONTSIZE",    (0,1), (-1,1), 14),
        ("ALIGN",       (0,0), (-1,-1), "CENTER"),
        ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [None, None]),
        ("BOX",         (0,0), (-1,-1), 1, GRAY),
        ("INNERGRID",   (0,0), (-1,-1), 0.5, GRAY),
        ("TOPPADDING",  (0,0), (-1,-1), 8),
        ("BOTTOMPADDING",(0,0),(-1,-1), 8),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 14))

    # ── GST Calculation table ───────────────────────────────────────────────
    story.append(Paragraph("GST Breakdown by Category", ParagraphStyle(
        "SectionHead", fontName="Helvetica-Bold", fontSize=13,
        textColor=NAVY, spaceAfter=6
    )))

    # Group by category
    from collections import defaultdict
    cat_totals = defaultdict(float)
    for e in month_entries:
        cat_totals[(e["category"], e["type"])] += e["amount"]

    gst_rows = [["Category", "Type", "Taxable Amount", "GST Rate", "GST Amount"]]
    total_gst_collected = 0
    total_gst_paid = 0

    for (cat, typ), amt in sorted(cat_totals.items()):
        rate = GST_RATES.get(cat, 5)
        gst_amt = round(amt * rate / 100, 2)
        if typ == "income":
            total_gst_collected += gst_amt
        else:
            total_gst_paid += gst_amt
        gst_rows.append([
            cat.replace("_", " ").title(),
            "Income" if typ == "income" else "Expense",
            f"₹{amt:,.2f}",
            f"{rate}%",
            f"₹{gst_amt:,.2f}",
        ])

    gst_rows.append(["", "", "", "GST Payable (Net)", f"₹{max(0, total_gst_collected - total_gst_paid):,.2f}"])

    gst_table = Table(gst_rows, colWidths=[4.5*cm, 2.5*cm, 3.5*cm, 2.5*cm, 3.5*cm])
    gst_style = [
        ("BACKGROUND",  (0,0), (-1,0), NAVY),
        ("TEXTCOLOR",   (0,0), (-1,0), colors.white),
        ("FONTNAME",    (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE",    (0,0), (-1,-1), 9),
        ("ALIGN",       (2,0), (-1,-1), "RIGHT"),
        ("BOX",         (0,0), (-1,-1), 1, GRAY),
        ("INNERGRID",   (0,0), (-1,-2), 0.3, GRAY),
        ("ROWBACKGROUNDS", (0,1), (-1,-2), [LIGHT, colors.white]),
        ("FONTNAME",    (0,-1), (-1,-1), "Helvetica-Bold"),
        ("BACKGROUND",  (0,-1), (-1,-1), colors.HexColor("#FFF3E0")),
        ("LINEABOVE",   (0,-1), (-1,-1), 1.5, SAFFRON),
        ("TOPPADDING",  (0,0), (-1,-1), 5),
        ("BOTTOMPADDING",(0,0),(-1,-1), 5),
    ]
    gst_table.setStyle(TableStyle(gst_style))
    story.append(gst_table)
    story.append(Spacer(1, 14))

    # ── Transaction list ────────────────────────────────────────────────────
    story.append(Paragraph("Transaction Log", ParagraphStyle(
        "SectionHead", fontName="Helvetica-Bold", fontSize=13,
        textColor=NAVY, spaceAfter=6
    )))

    txn_rows = [["Date", "Item", "Type", "Qty", "Amount", "Source"]]
    for e in sorted(month_entries, key=lambda x: x["date"], reverse=True)[:50]:
        qty = f"{e['quantity']} {e.get('unit','')}" if e.get("quantity") else "—"
        txn_rows.append([
            e["date"],
            (e["item"] or "")[:25],
            "↑ Income" if e["type"] == "income" else "↓ Expense",
            qty,
            f"₹{e['amount']:,.0f}",
            e.get("source", "voice"),
        ])

    txn_table = Table(txn_rows, colWidths=[2.4*cm, 4.5*cm, 2.2*cm, 2.5*cm, 2.4*cm, 2.5*cm])
    txn_table.setStyle(TableStyle([
        ("BACKGROUND",  (0,0), (-1,0), NAVY),
        ("TEXTCOLOR",   (0,0), (-1,0), colors.white),
        ("FONTNAME",    (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE",    (0,0), (-1,-1), 8),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [LIGHT, colors.white]),
        ("BOX",         (0,0), (-1,-1), 0.5, GRAY),
        ("INNERGRID",   (0,0), (-1,-1), 0.3, GRAY),
        ("TOPPADDING",  (0,0), (-1,-1), 4),
        ("BOTTOMPADDING",(0,0),(-1,-1), 4),
        ("ALIGN",       (4,0), (4,-1), "RIGHT"),
    ]))
    story.append(txn_table)

    # ── Footer ──────────────────────────────────────────────────────────────
    story.append(Spacer(1, 16))
    story.append(HRFlowable(width="100%", thickness=1, color=GRAY))
    story.append(Paragraph(
        f"Generated by VoiceKhata · {date.today().strftime('%d %B %Y')} · "
        "This is a self-generated summary for reference only.",
        ParagraphStyle("Footer", fontName="Helvetica", fontSize=7,
                       textColor=GRAY, alignment=TA_CENTER, spaceBefore=4)
    ))

    doc.build(story)
    return buf.getvalue()

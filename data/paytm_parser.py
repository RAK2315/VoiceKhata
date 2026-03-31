"""
Paytm transaction CSV parser.
Maps UPI/Paytm transaction history to ledger entries.
"""
import pandas as pd
from datetime import datetime


# Common Paytm CSV column name variants
DATE_COLS    = ["Date", "Transaction Date", "date", "TransactionDate"]
AMOUNT_COLS  = ["Amount", "amount", "Debit", "Credit", "Transaction Amount"]
TYPE_COLS    = ["Transaction Type", "Type", "type", "Txn Type", "transaction_type"]
DESC_COLS    = ["Description", "Narration", "Remarks", "description", "Merchant Name"]
TXNID_COLS   = ["Transaction ID", "Order ID", "Txn ID", "txn_id", "Reference No"]


def _find_col(df, candidates):
    for c in candidates:
        if c in df.columns:
            return c
    return None


def parse_paytm_csv(filepath_or_buffer) -> list[dict]:
    """
    Parse a Paytm transaction CSV.
    Returns list of dicts ready for insert_entries_bulk.
    """
    df = pd.read_csv(filepath_or_buffer)
    df.columns = df.columns.str.strip()

    date_col  = _find_col(df, DATE_COLS)
    amt_col   = _find_col(df, AMOUNT_COLS)
    type_col  = _find_col(df, TYPE_COLS)
    desc_col  = _find_col(df, DESC_COLS)
    txnid_col = _find_col(df, TXNID_COLS)

    if not date_col or not amt_col:
        raise ValueError("Could not detect Date or Amount columns in CSV. "
                         f"Found columns: {list(df.columns)}")

    entries = []
    for _, row in df.iterrows():
        try:
            # Parse date
            raw_date = str(row[date_col]).strip()
            parsed_date = _parse_date(raw_date)
            if not parsed_date:
                continue

            # Parse amount (strip ₹, commas, spaces)
            raw_amt = str(row[amt_col]).replace("₹", "").replace(",", "").strip()
            amount = float(raw_amt)
            if amount <= 0:
                continue

            # Determine type
            entry_type = "expense"
            if type_col:
                t = str(row[type_col]).lower()
                if any(w in t for w in ["credit", "received", "incoming", "refund"]):
                    entry_type = "income"

            # Description
            desc = str(row[desc_col]).strip() if desc_col else "UPI Payment"
            txn_id = str(row[txnid_col]).strip() if txnid_col else ""

            # Auto-categorise from description keywords
            category = _auto_category(desc, entry_type)

            entries.append({
                "date": parsed_date,
                "type": entry_type,
                "item": _clean_desc(desc),
                "quantity": None,
                "unit": None,
                "amount": amount,
                "category": category,
                "source": "paytm_csv",
                "raw_text": f"txn:{txn_id} | {desc}",
            })
        except Exception:
            continue

    return entries


def _parse_date(raw: str) -> str | None:
    formats = [
        "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d",
        "%d/%m/%Y %H:%M:%S", "%d-%m-%Y %H:%M:%S",
        "%Y-%m-%d %H:%M:%S", "%d %b %Y", "%b %d, %Y",
    ]
    raw = raw.strip()
    for fmt in formats:
        try:
            return datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
        except ValueError:
            # Also try with just date portion
            try:
                date_part = raw.split(" ")[0]
                return datetime.strptime(date_part, fmt).strftime("%Y-%m-%d")
            except ValueError:
                continue
    return None


def _auto_category(desc: str, entry_type: str) -> str:
    d = desc.lower()
    if entry_type == "income":
        return "other_income"
    kw = {
        "milk": "raw_material", "atta": "raw_material", "flour": "raw_material",
        "sugar": "raw_material", "oil": "raw_material", "sabzi": "raw_material",
        "electricity": "utility", "bijli": "utility", "gas": "utility",
        "water": "utility", "rent": "rent",
        "auto": "transport", "rickshaw": "transport", "fuel": "transport",
        "petrol": "transport", "diesel": "transport",
        "salary": "labour", "wages": "labour", "helper": "labour",
    }
    for word, cat in kw.items():
        if word in d:
            return cat
    return "other_expense"


def _clean_desc(desc: str) -> str:
    """Truncate and clean description for item field."""
    desc = desc.strip()
    # Remove common UPI prefixes
    for prefix in ["UPI-", "NEFT-", "IMPS-", "Payment to ", "Paid to "]:
        if desc.upper().startswith(prefix.upper()):
            desc = desc[len(prefix):]
    return desc[:60]


def generate_sample_csv(path: str):
    """Generate a realistic sample Paytm CSV for demo."""
    import csv
    from datetime import date, timedelta

    rows = [
        ["Date", "Transaction ID", "Transaction Type", "Amount", "Description"],
    ]
    base = date.today()
    txns = [
        (-1, "T001", "Debit",  120.0, "Milk - Amul Dairy"),
        (-1, "T002", "Debit",  850.0, "Electricity Bill - BSES"),
        (-2, "T003", "Debit",  200.0, "Atta 10kg - Wholesale"),
        (-2, "T004", "Credit", 500.0, "Payment received - Customer"),
        (-3, "T005", "Debit",   80.0, "Auto Rickshaw fare"),
        (-3, "T006", "Debit",  300.0, "Helper wages"),
        (-5, "T007", "Debit",  150.0, "Sugar 5kg"),
        (-5, "T008", "Debit",   60.0, "Gas cylinder"),
        (-7, "T009", "Credit", 200.0, "Refund - cancelled order"),
        (-8, "T010", "Debit",  500.0, "Shop rent partial"),
    ]
    for day_offset, tid, ttype, amt, desc in txns:
        d = (base + timedelta(days=day_offset)).strftime("%d/%m/%Y")
        rows.append([d, tid, ttype, amt, desc])

    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerows(rows)

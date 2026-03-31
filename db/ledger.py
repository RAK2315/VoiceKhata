import sqlite3
import os
from datetime import date, datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "voicekhata.db")
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "schema.sql")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    with open(SCHEMA_PATH) as f:
        conn.executescript(f.read())
    conn.commit()
    conn.close()


# ── Entries ────────────────────────────────────────────────────────────────

def insert_entry(date_str, type_, item, quantity, unit, amount, category,
                 source="voice", raw_text=""):
    conn = get_conn()
    conn.execute(
        """INSERT INTO entries (date, type, item, quantity, unit, amount,
           category, source, raw_text) VALUES (?,?,?,?,?,?,?,?,?)""",
        (date_str, type_, item, quantity, unit, amount, category, source, raw_text)
    )
    conn.commit()
    conn.close()


def insert_entries_bulk(rows: list[dict]):
    """rows: list of dicts with keys matching insert_entry args"""
    conn = get_conn()
    for r in rows:
        conn.execute(
            """INSERT INTO entries (date, type, item, quantity, unit, amount,
               category, source, raw_text) VALUES (?,?,?,?,?,?,?,?,?)""",
            (r["date"], r["type"], r["item"], r.get("quantity"),
             r.get("unit"), r["amount"], r["category"],
             r.get("source", "voice"), r.get("raw_text", ""))
        )
    conn.commit()
    conn.close()


def get_all_entries(limit=500):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM entries ORDER BY date DESC, created_at DESC LIMIT ?",
        (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_entries_by_date_range(start: str, end: str):
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM entries WHERE date BETWEEN ? AND ? ORDER BY date DESC",
        (start, end)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_monthly_summary(year: int, month: int):
    conn = get_conn()
    prefix = f"{year}-{month:02d}"
    rows = conn.execute(
        """SELECT type, SUM(amount) as total, COUNT(*) as count
           FROM entries WHERE date LIKE ?
           GROUP BY type""",
        (f"{prefix}%",)
    ).fetchall()
    conn.close()
    return {r["type"]: {"total": r["total"], "count": r["count"]} for r in rows}


def get_category_breakdown(year: int, month: int):
    conn = get_conn()
    prefix = f"{year}-{month:02d}"
    rows = conn.execute(
        """SELECT category, type, SUM(amount) as total
           FROM entries WHERE date LIKE ?
           GROUP BY category, type ORDER BY total DESC""",
        (f"{prefix}%",)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_daily_totals(year: int, month: int):
    conn = get_conn()
    prefix = f"{year}-{month:02d}"
    rows = conn.execute(
        """SELECT date, type, SUM(amount) as total
           FROM entries WHERE date LIKE ?
           GROUP BY date, type ORDER BY date""",
        (f"{prefix}%",)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_entry(entry_id: int):
    conn = get_conn()
    conn.execute("DELETE FROM entries WHERE id=?", (entry_id,))
    conn.commit()
    conn.close()


def check_paytm_duplicate(txn_id: str) -> bool:
    """Check if a Paytm transaction ID already exists"""
    conn = get_conn()
    row = conn.execute(
        "SELECT id FROM entries WHERE raw_text LIKE ?",
        (f"%{txn_id}%",)
    ).fetchone()
    conn.close()
    return row is not None


# ── Co-op splits ───────────────────────────────────────────────────────────

def insert_coop_split(entry_id: int, vendor_name: str, share_amount: float):
    conn = get_conn()
    conn.execute(
        "INSERT INTO coop_splits (entry_id, vendor_name, share_amount) VALUES (?,?,?)",
        (entry_id, vendor_name, share_amount)
    )
    conn.commit()
    conn.close()


def get_coop_splits():
    conn = get_conn()
    rows = conn.execute(
        """SELECT cs.*, e.item, e.date, e.amount as total_amount
           FROM coop_splits cs JOIN entries e ON cs.entry_id = e.id
           ORDER BY e.date DESC"""
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── Health Score ───────────────────────────────────────────────────────────

def get_health_score_data():
    """Pull raw data needed to compute the Business Health Score"""
    conn = get_conn()

    # Days with at least one entry in last 30 days
    logging_days = conn.execute(
        """SELECT COUNT(DISTINCT date) as days
           FROM entries
           WHERE date >= date('now','-30 days')"""
    ).fetchone()["days"]

    # Revenue trend: last 30 vs previous 30
    recent_rev = conn.execute(
        """SELECT COALESCE(SUM(amount),0) as rev FROM entries
           WHERE type='income' AND date >= date('now','-30 days')"""
    ).fetchone()["rev"]

    prev_rev = conn.execute(
        """SELECT COALESCE(SUM(amount),0) as rev FROM entries
           WHERE type='income'
           AND date BETWEEN date('now','-60 days') AND date('now','-31 days')"""
    ).fetchone()["rev"]

    # Expense ratio (expenses / income last 30 days)
    total_exp = conn.execute(
        """SELECT COALESCE(SUM(amount),0) as exp FROM entries
           WHERE type='expense' AND date >= date('now','-30 days')"""
    ).fetchone()["exp"]

    # GST-compliant categories present?
    gst_cats = conn.execute(
        """SELECT COUNT(DISTINCT category) as cats FROM entries
           WHERE date >= date('now','-30 days')"""
    ).fetchone()["cats"]

    conn.close()
    return {
        "logging_days": logging_days,
        "recent_revenue": recent_rev,
        "prev_revenue": prev_rev,
        "total_expense": total_exp,
        "gst_categories": gst_cats,
    }

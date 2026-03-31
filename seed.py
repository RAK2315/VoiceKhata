"""
Generates realistic 30-day sample data for a chai stall vendor.
Run once to populate the demo database.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from datetime import date, timedelta
import random
from db.ledger import init_db, insert_entries_bulk
from data.paytm_parser import generate_sample_csv

random.seed(42)

INCOME_ITEMS = [
    ("chai",    "beverage_sales", "cups",  20, 150, 300),
    ("samosa",  "food_sales",     "plate", 30,  50, 120),
    ("poha",    "food_sales",     "plate", 40,  40,  90),
    ("pakora",  "food_sales",     "plate", 30,  30,  80),
]

EXPENSE_ITEMS = [
    ("milk",        "raw_material", "litre", 60,  0.5, 3.0),
    ("tea leaves",  "raw_material", "kg",    500, 0.1, 0.5),
    ("sugar",       "raw_material", "kg",    55,  0.2, 1.0),
    ("oil",         "raw_material", "litre", 130, 0.2, 0.5),
    ("flour",       "raw_material", "kg",    45,  0.5, 2.0),
    ("electricity", "utility",      None,    None, None, None),
    ("gas",         "utility",      None,    None, None, None),
    ("helper wages","labour",       None,    None, None, None),
]


def generate_30_days():
    today = date.today()
    entries = []

    for day_back in range(30, 0, -1):
        d = (today - timedelta(days=day_back)).isoformat()
        # Skip ~15% of days (vendor took off)
        if random.random() < 0.15:
            continue

        # Income entries
        for item, cat, unit, price_per, q_min, q_max in INCOME_ITEMS:
            if random.random() < 0.7:  # not all items every day
                qty = random.randint(int(q_min), int(q_max))
                amount = round(qty * price_per * random.uniform(0.9, 1.1))
                entries.append({
                    "date": d, "type": "income", "item": item,
                    "quantity": qty, "unit": unit, "amount": amount,
                    "category": cat, "source": "voice",
                    "raw_text": f"[sample] {qty} {unit} {item}"
                })

        # Expense entries (not every day)
        for item, cat, unit, price, q_min, q_max in EXPENSE_ITEMS:
            if item == "electricity" and day_back == 7:
                entries.append({
                    "date": d, "type": "expense", "item": item,
                    "quantity": None, "unit": None, "amount": random.randint(700, 1000),
                    "category": cat, "source": "voice", "raw_text": "[sample] electricity bill"
                })
            elif item == "helper wages" and day_back % 7 == 0:
                entries.append({
                    "date": d, "type": "expense", "item": item,
                    "quantity": None, "unit": None, "amount": 500,
                    "category": cat, "source": "voice", "raw_text": "[sample] weekly wages"
                })
            elif item not in ("electricity", "helper wages") and random.random() < 0.4:
                if q_min is None or q_max is None:
                    continue
                qty = round(random.uniform(q_min, q_max), 1)
                amount = round(qty * price * random.uniform(0.95, 1.05))
                entries.append({
                    "date": d, "type": "expense", "item": item,
                    "quantity": qty, "unit": unit, "amount": amount,
                    "category": cat, "source": "voice",
                    "raw_text": f"[sample] {qty} {unit} {item}"
                })

    return entries


if __name__ == "__main__":
    print("Initialising database...")
    init_db()
    print("Inserting 30 days of sample data...")
    entries = generate_30_days()
    insert_entries_bulk(entries)
    print(f"  ✓ {len(entries)} entries inserted")

    print("Generating sample Paytm CSV...")
    csv_path = os.path.join(os.path.dirname(__file__), "sample_data", "paytm_sample.csv")
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    generate_sample_csv(csv_path)
    print(f"  ✓ Saved to {csv_path}")
    print("\nDone! Run: streamlit run app.py")

"""Category definitions and anomaly detection for Hindi alerts."""

CATEGORIES = {
    "food_sales":       {"label": "Food Sales",       "type": "income",  "emoji": "🍛"},
    "beverage_sales":   {"label": "Beverage Sales",   "type": "income",  "emoji": "☕"},
    "vegetable_sales":  {"label": "Vegetable Sales",  "type": "income",  "emoji": "🥦"},
    "raw_material":     {"label": "Raw Material",     "type": "expense", "emoji": "🌾"},
    "utility":          {"label": "Utilities",        "type": "expense", "emoji": "⚡"},
    "labour":           {"label": "Labour",           "type": "expense", "emoji": "👷"},
    "transport":        {"label": "Transport",        "type": "expense", "emoji": "🚛"},
    "rent":             {"label": "Rent",             "type": "expense", "emoji": "🏠"},
    "equipment":        {"label": "Equipment",        "type": "expense", "emoji": "🔧"},
    "other_expense":    {"label": "Other Expense",    "type": "expense", "emoji": "📦"},
    "other_income":     {"label": "Other Income",     "type": "income",  "emoji": "💰"},
}

GST_RATE_MAP = {
    "food_sales": 5, "beverage_sales": 5, "vegetable_sales": 0,
    "raw_material": 5, "utility": 18, "labour": 18,
    "transport": 5, "rent": 18, "equipment": 18,
    "other_expense": 5, "other_income": 5,
}


def check_anomalies(entries_today: list, entries_30d: list) -> list[str]:
    """
    Compare today's totals vs 30-day daily average.
    Returns list of Hindi alert strings if anomalies found.
    """
    alerts = []

    if not entries_30d or not entries_today:
        return alerts

    # Compute 30-day daily averages
    from collections import defaultdict
    daily_exp = defaultdict(float)
    daily_inc = defaultdict(float)
    for e in entries_30d:
        if e["type"] == "expense":
            daily_exp[e["date"]] += e["amount"]
        else:
            daily_inc[e["date"]] += e["amount"]

    avg_expense = sum(daily_exp.values()) / max(len(daily_exp), 1)
    avg_income  = sum(daily_inc.values())  / max(len(daily_inc), 1)

    today_exp = sum(e["amount"] for e in entries_today if e["type"] == "expense")
    today_inc = sum(e["amount"] for e in entries_today if e["type"] == "income")

    if avg_expense > 0 and today_exp > avg_expense * 1.4:
        pct = int((today_exp / avg_expense - 1) * 100)
        alerts.append(
            f"⚠️ Aaj ka kharcha {pct}% zyada raha — average se kaafi upar hai. Dekho kahan gaya."
        )

    if avg_income > 0 and today_inc < avg_income * 0.6:
        pct = int((1 - today_inc / avg_income) * 100)
        alerts.append(
            f"📉 Aaj ki kamai {pct}% kam rahi — kya aaj bheed kam thi?"
        )

    if avg_income > 0 and today_inc > avg_income * 1.5:
        alerts.append("🎉 Aaj ki kamai bahut badiya rahi! Record karo aur celebrate karo.")

    return alerts

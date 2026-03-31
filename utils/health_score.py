"""
Business Health Score (0–100)
Weights:
  - Logging consistency (30 days)  → 35 pts
  - Revenue trend (vs prev 30 days) → 25 pts
  - Expense ratio (lower = better)  → 25 pts
  - Category diversity (GST-ready)  → 15 pts
"""


def compute_score(data: dict) -> dict:
    """
    data keys: logging_days, recent_revenue, prev_revenue,
               total_expense, gst_categories
    Returns dict with score (0-100), breakdown, grade, advice.
    """
    # 1. Logging consistency: max 35 pts (35 pts = 30/30 days)
    days = min(data.get("logging_days", 0), 30)
    consistency_score = round((days / 30) * 35)

    # 2. Revenue trend: max 25 pts
    recent = data.get("recent_revenue", 0)
    prev   = data.get("prev_revenue", 0)
    if prev == 0:
        trend_score = 12  # neutral if no history
    else:
        growth = (recent - prev) / prev
        if growth >= 0.20:
            trend_score = 25
        elif growth >= 0.05:
            trend_score = 20
        elif growth >= 0:
            trend_score = 15
        elif growth >= -0.10:
            trend_score = 10
        else:
            trend_score = 5

    # 3. Expense ratio: max 25 pts (lower expense/income ratio = better)
    if recent == 0:
        expense_score = 12
    else:
        ratio = data.get("total_expense", 0) / recent
        if ratio <= 0.30:
            expense_score = 25
        elif ratio <= 0.50:
            expense_score = 20
        elif ratio <= 0.70:
            expense_score = 12
        elif ratio <= 0.90:
            expense_score = 6
        else:
            expense_score = 2

    # 4. Category diversity: max 15 pts
    cats = data.get("gst_categories", 0)
    diversity_score = min(cats * 3, 15)

    total = consistency_score + trend_score + expense_score + diversity_score

    # Grade
    if total >= 80:
        grade, color = "A", "#00C9A7"
    elif total >= 60:
        grade, color = "B", "#F4A225"
    elif total >= 40:
        grade, color = "C", "#FFC85A"
    else:
        grade, color = "D", "#E05C5C"

    # Hindi advice
    advice = _get_advice(consistency_score, trend_score, expense_score, total)

    return {
        "score": total,
        "grade": grade,
        "color": color,
        "breakdown": {
            "consistency": consistency_score,
            "trend": trend_score,
            "expense_ratio": expense_score,
            "diversity": diversity_score,
        },
        "advice": advice,
        "loan_ready": total >= 65,
    }


def _get_advice(consistency, trend, expense, total) -> str:
    if consistency < 15:
        return "Roz entries karein — 30 dinon ka record loan eligibility ke liye zaroori hai."
    if expense < 10:
        return "Kharcha bahut zyada hai. Raw material costs check karein."
    if trend < 10:
        return "Revenue pichle mahine se kam hai — new items try karein ya price review karein."
    if total >= 80:
        return "Badiya! Aap Paytm business loan ke liye eligible ho sakte hain."
    return "Acha chal raha hai — consistency banaye rakhein aur score badhega."

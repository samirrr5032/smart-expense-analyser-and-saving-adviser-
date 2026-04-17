from flask import Flask, jsonify, request
from flask_cors import CORS
from datetime import datetime, timedelta
import random
import json

app = Flask(__name__)
CORS(app)

# ─── Mock Transaction Data ────────────────────────────────────────────────────
CATEGORIES = {
    "Food & Dining": {"color": "#FF6B6B", "icon": "🍔", "budget": 8000},
    "Transport":     {"color": "#4ECDC4", "icon": "🚗", "budget": 4000},
    "Shopping":      {"color": "#FFE66D", "icon": "🛍️", "budget": 6000},
    "Entertainment": {"color": "#A78BFA", "icon": "🎮", "budget": 3000},
    "Healthcare":    {"color": "#34D399", "icon": "💊", "budget": 2000},
    "Utilities":     {"color": "#60A5FA", "icon": "💡", "budget": 3000},
    "Education":     {"color": "#F97316", "icon": "📚", "budget": 2500},
    "Savings":       {"color": "#10B981", "icon": "💰", "budget": 5000},
}

MERCHANTS = {
    "Food & Dining":    ["Zomato", "Swiggy", "McDonald's", "Domino's", "Local Dhaba", "Starbucks", "Cafe Coffee Day"],
    "Transport":        ["Ola", "Uber", "PMPML Bus", "Petrol Pump", "Metro Card", "Rapido"],
    "Shopping":         ["Amazon", "Flipkart", "Myntra", "Reliance Digital", "D-Mart", "Bigbasket"],
    "Entertainment":    ["Netflix", "Spotify", "PVR Cinemas", "BookMyShow", "Steam", "YouTube Premium"],
    "Healthcare":       ["Apollo Pharmacy", "MedPlus", "Practo", "Thyrocare", "Gym Membership"],
    "Utilities":        ["MSEDCL Electricity", "Airtel", "Jio", "Tata Sky", "Water Bill"],
    "Education":        ["Coursera", "Udemy", "Byju's", "Coaching Institute", "Book Store"],
    "Savings":          ["SBI RD", "LIC Premium", "Mutual Fund SIP", "PPF"],
}

def generate_transactions(months=6):
    transactions = []
    base_date = datetime.now()
    txn_id = 1

    for m in range(months):
        y = base_date.year
        mo = base_date.month - m
        while mo <= 0:
            mo += 12
            y -= 1
        month_date = base_date.replace(year=y, month=mo, day=1)
        for cat, meta in CATEGORIES.items():
            num_txns = random.randint(3, 10) if cat != "Savings" else random.randint(1, 2)
            for _ in range(num_txns):
                day = random.randint(1, 28)
                amount = round(random.uniform(
                    meta["budget"] * 0.05,
                    meta["budget"] * 0.35
                ), 2)
                txn_date = month_date.replace(day=day)
                transactions.append({
                    "id": txn_id,
                    "date": txn_date.strftime("%Y-%m-%d"),
                    "month": txn_date.strftime("%b %Y"),
                    "category": cat,
                    "merchant": random.choice(MERCHANTS[cat]),
                    "amount": amount,
                    "type": "credit" if cat == "Savings" else "debit",
                    "color": meta["color"],
                    "icon": meta["icon"],
                })
                txn_id += 1

    return sorted(transactions, key=lambda x: x["date"], reverse=True)

TRANSACTIONS = generate_transactions(6)

# ─── API Routes ───────────────────────────────────────────────────────────────

@app.route("/api/transactions", methods=["GET"])
def get_transactions():
    month_filter = request.args.get("month")
    if month_filter:
        filtered = [t for t in TRANSACTIONS if t["month"] == month_filter]
    else:
        filtered = TRANSACTIONS[:50]
    return jsonify({"transactions": filtered, "total": len(filtered)})


@app.route("/api/summary", methods=["GET"])
def get_summary():
    # Dynamically get the most recent month from the mock data to prevent date drift
    unique_months = list(dict.fromkeys(t["month"] for t in TRANSACTIONS))
    current_month = unique_months[0] if unique_months else datetime.now().strftime("%b %Y")
    current_txns = [t for t in TRANSACTIONS if t["month"] == current_month]

    total_spent = sum(t["amount"] for t in current_txns if t["type"] == "debit")
    total_saved = sum(t["amount"] for t in current_txns if t["type"] == "credit")

    # By category
    by_category = {}
    for t in current_txns:
        cat = t["category"]
        if cat not in by_category:
            by_category[cat] = {"total": 0, "count": 0, "color": t["color"], "icon": t["icon"],
                                 "budget": CATEGORIES[cat]["budget"]}
        by_category[cat]["total"] += t["amount"]
        by_category[cat]["count"] += 1

    # Monthly trend (last 6 months)
    monthly_trend = {}
    for t in TRANSACTIONS:
        m = t["month"]
        if m not in monthly_trend:
            monthly_trend[m] = {"spent": 0, "saved": 0}
        if t["type"] == "debit":
            monthly_trend[m]["spent"] += t["amount"]
        else:
            monthly_trend[m]["saved"] += t["amount"]

    # Sort months chronologically
    def parse_month(m):
        return datetime.strptime(m, "%b %Y")

    sorted_months = sorted(monthly_trend.keys(), key=parse_month)

    return jsonify({
        "current_month": current_month,
        "total_spent": round(total_spent, 2),
        "total_saved": round(total_saved, 2),
        "net_balance": round(total_saved - total_spent, 2),
        "by_category": by_category,
        "monthly_trend": [
            {"month": m, **monthly_trend[m]} for m in sorted_months
        ],
        "transaction_count": len(current_txns),
    })


@app.route("/api/insights", methods=["GET"])
def get_insights():
    # Dynamically extract current and previous months from the generated data
    unique_months = list(dict.fromkeys(t["month"] for t in TRANSACTIONS))
    current_month = unique_months[0] if len(unique_months) > 0 else datetime.now().strftime("%b %Y")
    prev_month = unique_months[1] if len(unique_months) > 1 else current_month

    curr = [t for t in TRANSACTIONS if t["month"] == current_month]
    prev = [t for t in TRANSACTIONS if t["month"] == prev_month]

    def cat_totals(txns):
        totals = {}
        for t in txns:
            totals[t["category"]] = totals.get(t["category"], 0) + t["amount"]
        return totals

    curr_totals = cat_totals(curr)
    prev_totals = cat_totals(prev)

    suggestions = []
    alerts = []
    wins = []

    for cat, meta in CATEGORIES.items():
        curr_amt = curr_totals.get(cat, 0)
        prev_amt = prev_totals.get(cat, 0)
        budget = meta["budget"]

        # Budget exceeded
        if curr_amt > budget and cat != "Savings":
            overshoot = curr_amt - budget
            pct = round((overshoot / budget) * 100, 1)
            alerts.append({
                "type": "warning",
                "category": cat,
                "icon": meta["icon"],
                "color": meta["color"],
                "message": f"You've exceeded your {cat} budget by ₹{overshoot:,.0f} ({pct}% over).",
                "action": f"Try reducing {cat} spending by ₹{overshoot/4:,.0f}/week."
            })

        # Spike vs last month
        if prev_amt > 0 and curr_amt > prev_amt * 1.3 and cat != "Savings":
            change = round(((curr_amt - prev_amt) / prev_amt) * 100, 1)
            suggestions.append({
                "type": "tip",
                "category": cat,
                "icon": meta["icon"],
                "color": meta["color"],
                "message": f"{cat} spending jumped {change}% vs last month.",
                "action": f"Review your {cat} transactions for unnecessary expenses."
            })

        # Good savings behavior
        if cat == "Savings" and curr_amt >= budget * 0.8:
            wins.append({
                "type": "success",
                "category": cat,
                "icon": "🎉",
                "color": "#10B981",
                "message": f"Great job! You've saved ₹{curr_amt:,.0f} this month.",
                "action": "Consider increasing your SIP by 10% next month."
            })

    # Savings rate
    total_spent = sum(curr_totals.get(c, 0) for c in CATEGORIES if c != "Savings")
    total_income_estimate = total_spent * 1.4  # mock estimate
    savings_rate = round((curr_totals.get("Savings", 0) / max(total_income_estimate, 1.0)) * 100, 1)

    return jsonify({
        "savings_rate": savings_rate,
        "alerts": alerts,
        "suggestions": suggestions,
        "wins": wins,
        "top_category": max(curr_totals, key=curr_totals.get) if curr_totals else "N/A",
        "total_insights": len(alerts) + len(suggestions) + len(wins),
    })


@app.route("/api/budget", methods=["GET"])
def get_budget():
    budgets = [
        {"category": cat, "budget": meta["budget"], "color": meta["color"], "icon": meta["icon"]}
        for cat, meta in CATEGORIES.items()
    ]
    return jsonify({"budgets": budgets})


if __name__ == "__main__":
    print("🚀 Smart Expense Analyzer API running on http://localhost:5000")
    app.run(debug=True, port=5000)

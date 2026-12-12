"""재무 도구: 실수령, 월 부담, 월 부담에 맞는 차값. LLM 없이 코드로 계산한다.

가정값은 config.py이고, 재무 플래너가 할부 기간이나 이율을 바꿔 부를 수 있다.
"""

from backend.config import (CAR_BUDGET_RATIO, LOAN_MONTHS, LOAN_RATE, MAINTENANCE_MONTHLY, TAKE_HOME_RATIO,
                            TRANSFER_COST_RATIO)


def _annuity(months, rate):
    """월 1만원씩 갚을 때 빌릴 수 있는 원금."""
    r = rate / 12
    return months if r == 0 else (1 - (1 + r) ** -months) / r


def take_home(annual_salary):
    """연봉 → 월 실수령 (만원)."""
    return round(annual_salary * TAKE_HOME_RATIO / 12, 1)


def monthly_cost(price, cash=0, months=LOAN_MONTHS, rate=LOAN_RATE):
    """차값을 현금으로 먼저 내고 나머지(이전비 포함)를 할부할 때 월 할부금, 월 유지비, 합계 (만원)."""
    loan = max(0.0, price * (1 + TRANSFER_COST_RATIO) - (cash or 0))
    installment = loan / _annuity(months, rate)
    return {"installment": round(installment, 1), "maintenance": MAINTENANCE_MONTHLY,
            "total": round(installment + MAINTENANCE_MONTHLY, 1), "loan": round(loan)}


def price_for_monthly(monthly_limit, cash=0, months=LOAN_MONTHS, rate=LOAN_RATE):
    """월 부담 한도(할부 + 유지비) 안에서 살 수 있는 차값 (만원)."""
    loan_budget = max(0.0, monthly_limit - MAINTENANCE_MONTHLY)
    return round((loan_budget * _annuity(months, rate) + (cash or 0)) / (1 + TRANSFER_COST_RATIO))


def facts(profile, budget_user=None):
    """재무 플래너에 미리 주는 계산 결과. 연봉이 없으면 None."""
    salary = profile.get("annual_salary")
    if salary is None:
        return None
    cash = profile.get("cash") or 0
    pay = take_home(salary)
    room = round(pay - (profile.get("fixed_expense_monthly") or 0), 1)
    line = round(max(0.0, room) * CAR_BUDGET_RATIO, 1)
    result = {
        "take_home_monthly": pay,
        "monthly_room": room,
        "maintenance_monthly": MAINTENANCE_MONTHLY,
        "burden_line": line,                          # 차량비가 이 금액(월 여유의 30%)을 넘으면 무리
        "price_at_line": price_for_monthly(line, cash),  # 무리로 보는 선에 맞춘 차값
        "cash": cash,
        "maintenance_exceeds_line": line < MAINTENANCE_MONTHLY,  # 유지비만으로 무리로 보는 선을 넘는다
        "assumptions": {"loan_months": LOAN_MONTHS, "loan_rate": LOAN_RATE, "transfer_cost_ratio": TRANSFER_COST_RATIO},
    }
    if budget_user:
        cost = monthly_cost(budget_user, cash)
        result["user_budget_monthly"] = {**cost, "share_of_room": round(cost["total"] / room, 2) if room > 0 else None}
    return result


def _summary(plan, user, line_price):
    """계산 결과 한 줄. 예산 판단(stance)에 따라 다르다."""
    budget = plan["budget"]
    if plan["stance"] == "unaffordable":
        return "지금 소득으로는 차량비 부담이 커요."
    if not user:
        return f"최대 예산 {budget:,}만원을 권장해요."
    if budget < user:
        return f"희망 {user:,.0f}만원보다 {user - budget:,.0f}만원 낮은 {budget:,}만원을 최대 예산으로 권장해요."
    if budget > user:
        return f"희망 {user:,.0f}만원보다 여유가 있어 {budget:,}만원까지 함께 봐요."
    if line_price >= user:
        return f"희망 {user:,.0f}만원은 무리 없는 범위예요."
    return f"희망 {user:,.0f}만원으로 찾아요."


def explain(profile, plan, user_budget=None):
    """예산 계산 안내: 화면이 수식으로 그릴 입력값과 단계별 결과, 한 줄 요약. 처음 예산을 정할 때 한 번 보여 준다.
    plan: 재무 플래너의 판단(financial_planner.run). 플래너가 사정을 보고 계산과 다른 예산을 정했으면 그 이유를 note로 붙인다."""
    f = facts(profile)
    if f is None or plan is None:
        return None
    loan = max(0.0, f["burden_line"] - MAINTENANCE_MONTHLY) * _annuity(LOAN_MONTHS, LOAN_RATE)
    adjusted = plan["stance"] != "unaffordable" and plan["budget"] != f["price_at_line"]
    return {
        "inputs": {
            "annual_salary": profile["annual_salary"],
            "take_home_ratio": TAKE_HOME_RATIO,
            "fixed_expense_monthly": profile.get("fixed_expense_monthly") or 0,
            "car_budget_ratio": CAR_BUDGET_RATIO,
            "maintenance_monthly": MAINTENANCE_MONTHLY,
            "loan_months": LOAN_MONTHS,
            "loan_rate": LOAN_RATE,
            "cash": f["cash"],
            "transfer_cost_ratio": TRANSFER_COST_RATIO,
        },
        "values": {
            "take_home_monthly": f["take_home_monthly"],  # 월 실수령
            "monthly_room": f["monthly_room"],            # 월 여유
            "burden_line": f["burden_line"],              # 차에 쓸 수 있는 월 한도 (할부 + 유지비)
            "loan": round(loan),                          # 그 한도로 갚을 수 있는 할부 원금
            "price_at_line": f["price_at_line"],          # 무리 없는 최대 차값
        },
        "budget": plan["budget"],
        "user_budget": user_budget,
        "stance": plan["stance"],
        "summary": _summary(plan, user_budget, f["price_at_line"]),
        "note": plan["reason"] if adjusted else None,
    }


def burden(price, profile):
    """매물 한 대의 월 부담과 월 여유 대비 비율. 연봉을 모르면 월 부담만."""
    cost = monthly_cost(price, profile.get("cash") or 0)
    f = facts(profile)
    share = round(cost["total"] / f["monthly_room"], 2) if f and f["monthly_room"] > 0 else None
    return {"monthly_total": cost["total"], "share_of_room": share}

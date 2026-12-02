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


def burden(price, profile):
    """매물 한 대의 월 부담과 월 여유 대비 비율. 연봉을 모르면 월 부담만."""
    cost = monthly_cost(price, profile.get("cash") or 0)
    f = facts(profile)
    share = round(cost["total"] / f["monthly_room"], 2) if f and f["monthly_room"] > 0 else None
    return {"monthly_total": cost["total"], "share_of_room": share}

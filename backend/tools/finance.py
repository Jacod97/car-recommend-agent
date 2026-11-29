"""재무: 연봉, 월 고정 지출, 차에 쓸 현금으로 감당 가능한 가격 상한과 월 한도를 계산한다. LLM 없이 코드로 계산한다."""

from backend.config import (CAR_BUDGET_RATIO, LOAN_MONTHS, LOAN_RATE, MAINTENANCE_MONTHLY, TAKE_HOME_RATIO,
                            TRANSFER_COST_RATIO)


def _annuity_factor():
    """월 1만원씩 갚을 때 빌릴 수 있는 원금."""
    r = LOAN_RATE / 12
    return (1 - (1 + r) ** -LOAN_MONTHS) / r


def monthly_payment(price, cash=0):
    """차값 price를 현금 cash로 먼저 내고 나머지를 할부할 때 월 할부금 (이전비 포함)."""
    loan = max(0.0, price * (1 + TRANSFER_COST_RATIO) - (cash or 0))
    return loan / _annuity_factor()


def calculate(profile):
    """profile: 설문(dict). 연봉이 없으면 계산하지 않는다(None)."""
    salary = profile.get("annual_salary")
    if salary is None:
        return None
    cash = profile.get("cash") or 0
    take_home = salary * TAKE_HOME_RATIO / 12
    room = take_home - (profile.get("fixed_expense_monthly") or 0)
    monthly_limit = max(0.0, room * CAR_BUDGET_RATIO)       # 할부 + 유지비
    loan_budget = max(0.0, monthly_limit - MAINTENANCE_MONTHLY)
    price_cap = (loan_budget * _annuity_factor() + cash) / (1 + TRANSFER_COST_RATIO)
    return {
        "take_home_monthly": round(take_home),
        "monthly_room": round(room),
        "monthly_limit": round(monthly_limit),
        "maintenance_monthly": MAINTENANCE_MONTHLY,
        "price_cap": round(price_cap),
        "affordable": loan_budget > 0,
    }


def over_cap(price, finance):
    return finance is not None and price is not None and price > finance["price_cap"]

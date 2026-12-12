"""재무 플래너: 재무 도구로 실수령과 월 부담을 계산하고, 그 숫자로 사용자에게 맞는 차량 예산을 판단한다.

예산과 판단은 에이전트가 정한다. 코드는 예산이 양수인지 확인하고, 월 할부금과 유지비를 도구로 다시 계산해 붙인다.
"""

from backend import llm
from backend.schemas import FinancePlan, MonthlyCostArgs, PriceForMonthlyArgs, TakeHomeArgs
from backend.tools import finance

INSTRUCTIONS = """너는 중고차 구매 상담의 재무 플래너다. 재무 계산 결과(facts), 희망 가격(budget_user), 재무 사정(notes)을 보고 이 사용자에게 맞는 차량 예산을 판단한다. 금액은 만원이다.
- 숫자는 도구로 계산한다. facts에는 기본 가정(60개월, 연 6%, 이전비 7%, 유지비 월 23)으로 계산한 값이 이미 있다. 할부 기간이나 현금 사용처럼 다른 가정이 필요하면 도구를 부른다.
- 기준: 차량비(월 할부금 + 유지비)가 월 여유(monthly_room)의 30%(burden_line) 안쪽이면 무리가 없다. price_at_line이 그 선에 맞춘 차값이다. 이 선을 기준으로 현금, 희망 가격, notes를 함께 보고 예산을 정한다.
- 대출 상환이 있거나 결혼·이사를 앞두었거나 현금을 거의 다 쓰게 되면 낮게 잡는다.
- 유지비만으로 burden_line을 넘거나(maintenance_exceeds_line) 월 여유가 유지비보다 작으면 stance를 unaffordable로 낸다.
  이때 budget에는 그래도 보겠다는 사용자에게 먼저 보여 줄, 부담이 가장 적은 가격대의 상한을 낸다. 보통 1,000만원이고, 현금이 더 많으면 현금으로 살 수 있는 차값까지 올린다.
- proceed가 true이면 사용자가 무리라는 안내를 이미 들었다. 그 뒤 희망 가격(budget_user)이나 notes로 더 비싼 차를 원했으면 그 뜻을 따라 budget을 올리고, 무리라는 판단은 reason에 남긴다.
- stance: 무리가 아니면 희망 가격보다 높게 잡을 때 raise, 같으면 keep, 낮게 잡을 때 lower. 희망 가격이 없으면 keep.
- budget은 언제나 양수로 낸다.
- reason: 판단 근거 1~3문장. 사용자와 추천 에이전트에게 그대로 보여 준다. 월 여유, 월 부담, 그 비율을 facts와 도구 결과의 숫자 그대로 밝힌다. 계산하지 않은 숫자는 쓰지 않는다.
  비율은 "23%"처럼 퍼센트로, 금액은 "45만원"처럼 쓴다. 필드 이름(price_at_line, burden_line 등)은 쓰지 않고 "무리가 없는 최대 차값 2,660만원"처럼 풀어 쓴다.
  unaffordable이면 지금은 차를 사지 않는 쪽을 권하고, 그래도 보시겠다면 budget 이하 차부터 보여 드린다고 덧붙인다.
"""

TOOLS = [
    llm.tool("take_home", TakeHomeArgs, "연봉 → 월 실수령(만원)", lambda annual_salary: finance.take_home(annual_salary)),
    llm.tool("monthly_cost", MonthlyCostArgs, "차값, 현금, 할부 기간, 연 이율 → 월 할부금, 월 유지비, 합계(만원)",
             lambda price, cash, months, rate: finance.monthly_cost(price, cash, months, rate)),
    llm.tool("price_for_monthly", PriceForMonthlyArgs, "월 부담 한도(할부+유지비), 현금, 할부 기간, 연 이율 → 살 수 있는 차값(만원)",
             lambda monthly_limit, cash, months, rate: finance.price_for_monthly(monthly_limit, cash, months, rate)),
]


def run(profile, budget):
    """budget.agent에 넣을 판단: {budget, stance, monthly, reason, facts}. 연봉이 없으면 None."""
    facts = finance.facts(profile, budget.get("user"))
    if facts is None:
        return None
    data = {"facts": facts, "budget_user": budget.get("user"), "notes": budget.get("notes", []),
            "proceed": budget.get("proceed", False)}
    out = llm.parse("financial_planner", INSTRUCTIONS, data, FinancePlan, tools=TOOLS, max_rounds=2)
    if out.budget <= 0:  # 예산이 비면 검색 가격을 정할 수 없어서 한 번 더 시킨다
        data["previous"] = {"problem": f"budget이 {out.budget}입니다. 양수 예산을 내야 합니다."}
        out = llm.parse("financial_planner", INSTRUCTIONS, data, FinancePlan, tools=TOOLS, max_rounds=2)
        if out.budget <= 0:
            raise llm.LLMError(f"financial_planner: 예산이 {out.budget}입니다")

    value, user = round(out.budget), budget.get("user")
    stance = out.stance
    if stance != "unaffordable":
        stance = "keep" if not user or value == round(user) else "raise" if value > user else "lower"
    return {"budget": value, "stance": stance, "reason": out.reason, "monthly": finance.monthly_cost(value, facts["cash"]),
            "facts": {k: facts[k] for k in ("monthly_room", "burden_line", "price_at_line", "cash")}}

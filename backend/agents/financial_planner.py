"""재무 플래너: 재무 도구로 실수령과 월 부담을 계산하고, 그 숫자로 사용자에게 맞는 차량 예산을 판단한다.

코드가 출력을 검증한다: 월 여유가 유지비보다 작으면 unaffordable로 고정하고, 예산이 무리로 보는 선을 넘으면 그 선으로 낮추고,
월 할부금과 유지비는 도구로 다시 계산해 붙인다.
"""

from backend import llm
from backend.schemas import FinancePlan, MonthlyCostArgs, PriceForMonthlyArgs, TakeHomeArgs
from backend.tools import finance

INSTRUCTIONS = """너는 중고차 구매 상담의 재무 플래너다. 재무 계산 결과(facts), 희망 가격(budget_user), 재무 사정(notes)을 보고 이 사용자에게 맞는 차량 예산을 판단한다. 금액은 만원이다.
- 숫자는 도구로 계산한다. facts에는 기본 가정(60개월, 연 6%, 이전비 7%, 유지비 월 23)으로 계산한 값이 이미 있다. 사용자가 할부 기간을 말했거나 다른 가정이 필요할 때만 도구를 부른다.
- 무리로 보는 선: 차량비(월 할부금 + 유지비)가 월 여유(monthly_room)의 30%(burden_line)를 넘을 때. price_at_line이 그 선에 맞춘 차값이다. 예산은 이 선을 넘지 않게 잡는다.
- 대출 상환이 있거나 결혼·이사를 앞두었거나 현금을 거의 다 쓰게 되면 선보다 낮게 잡는다.
- stance: 희망 가격보다 높게 잡으면 raise, 같으면 keep, 낮게 잡으면 lower. 희망 가격이 없으면 keep.
- price_at_line이 매물을 사기 어려울 만큼 낮으면(유지비만으로 선을 넘는 경우) stance를 unaffordable, budget을 null로 낼 수 있다.
- reason: 판단 근거 1~3문장. 사용자와 추천 에이전트에게 그대로 보여 준다. 월 여유, 월 부담, 그 비율을 facts와 도구 결과의 숫자 그대로 밝힌다. 계산하지 않은 숫자는 쓰지 않는다.
  비율은 "23%"처럼 퍼센트로, 금액은 "45만원"처럼 쓴다. 필드 이름(price_at_line, burden_line 등)은 쓰지 않고 "무리가 없는 최대 차값 2,660만원"처럼 풀어 쓴다.
  unaffordable이면 지금은 차를 사지 않는 쪽을 권하고, 그래도 보시겠다면 부담이 적은 범위로 찾아 드린다고 덧붙인다.
"""

TOOLS = [
    llm.tool("take_home", TakeHomeArgs, "연봉 → 월 실수령(만원)", lambda annual_salary: finance.take_home(annual_salary)),
    llm.tool("monthly_cost", MonthlyCostArgs, "차값, 현금, 할부 기간, 연 이율 → 월 할부금, 월 유지비, 합계(만원)",
             lambda price, cash, months, rate: finance.monthly_cost(price, cash, months, rate)),
    llm.tool("price_for_monthly", PriceForMonthlyArgs, "월 부담 한도(할부+유지비), 현금, 할부 기간, 연 이율 → 살 수 있는 차값(만원)",
             lambda monthly_limit, cash, months, rate: finance.price_for_monthly(monthly_limit, cash, months, rate)),
]


UNAFFORDABLE = ("월 여유가 {room:,.0f}만원인데 차는 유지비(보험, 유류, 정비)만 월 {maintenance}만원쯤 듭니다. "
                "지금은 차를 사지 않는 쪽을 권해요. 그래도 보시겠다면 부담이 가장 적은 범위로 찾아 드릴게요.")


def run(profile, budget):
    """budget.agent에 넣을 판단: {budget, stance, monthly, reason, facts}. 연봉이 없으면 None."""
    facts = finance.facts(profile, budget.get("user"))
    if facts is None:
        return None
    summary = {k: facts[k] for k in ("monthly_room", "burden_line", "price_at_line", "cash")}
    if facts["unaffordable"]:  # 월 여유가 유지비보다 작으면 판단할 것이 없다. 에이전트를 부르지 않고 숫자로 근거를 쓴다
        reason = UNAFFORDABLE.format(room=max(0, facts["monthly_room"]), maintenance=facts["maintenance_monthly"])
        return {"budget": None, "stance": "unaffordable", "monthly": None, "reason": reason, "facts": summary}
    data = {"facts": facts, "budget_user": budget.get("user"), "notes": budget.get("notes", [])}
    out = llm.parse("financial_planner", INSTRUCTIONS, data, FinancePlan, tools=TOOLS, max_rounds=2)

    plan = {"budget": out.budget, "stance": out.stance, "reason": out.reason}
    if out.stance == "unaffordable":
        plan.update(budget=None, monthly=None)
    else:
        value = out.budget if out.budget and out.budget > 0 else facts["price_at_line"]
        if value > facts["price_at_line"]:
            plan["clamped_from"] = value  # 무리로 보는 선을 넘어서 선으로 낮춤
            value = facts["price_at_line"]
        user = budget.get("user")
        plan["budget"] = round(value)
        plan["stance"] = "keep" if not user or round(value) == round(user) else "raise" if value > user else "lower"
        plan["monthly"] = finance.monthly_cost(value, facts["cash"])
    plan["facts"] = summary
    return plan

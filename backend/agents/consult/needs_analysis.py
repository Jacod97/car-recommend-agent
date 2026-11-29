"""니즈 분석: 설문과 대화를 필수 조건, 모델 수준 니즈, 매물 수준 니즈로 정리한다."""

from backend import llm
from backend.schemas import Needs

INSTRUCTIONS = """너는 중고차 추천 시스템의 니즈 분석 에이전트다. 설문(profile)과 대화(conversation)를 보고 니즈를 정리한다.
이전 니즈가 있어도 대화 전체로 처음부터 다시 짠다. 금액 단위는 만원이다.

- required(필수 조건)는 매물을 거르는 강한 제약이다. 사용자가 분명히 원하거나 싫다고 한 것만 넣고, 추론한 조건은 넣지 않는다.
  - body_types: 설문 car_types를 매물 차종으로 바꾼다. light → 경차, sedan → 소형차·준중형차·중형차·대형차, suv → SUV.
    대화에서 차종을 바꾸면 대화를 따른다. 비우면 차종 제한 없음. 쓸 수 있는 값: 경차, 소형차, 준중형차, 중형차, 대형차, SUV, RV
  - exclude_fuels, no_accident, max_mileage, min_year: 사용자가 말했을 때만. 아니면 [], false, null, null
- price_target: 설문 price. 대화에서 가격을 다시 말하면 그 값. 둘 다 없으면 null.
- weights(0~1): 기본 price 0.2, value 0.15, year 0.15, mileage 0.15, accident 0.15, history 0.1, fuel 0.1.
  - usages에 commute나 long_distance가 있으면 fuel을 0.2로 올리고 prefer_fuels에 하이브리드를 넣는다.
  - weekend만 있으면(단거리·주말 위주) avoid_fuels에 디젤을 넣는다.
  - 오래 탈 생각이면 history와 accident를 올린다. 대화에서 중요하다고 한 항목도 올린다.
- prefer_fuels, avoid_fuels: 연료 값은 가솔린, 디젤, 하이브리드, 전기, LPG, 수소, PHEV
- model_level: 후보 모델을 고를 때 쓸 니즈를 짧은 문장 몇 개로. family면 "2열이 넓은 중형 이상", 출퇴근이면 "연비 좋은 차" 같은 것.
- rejected: 사용자가 마음에 안 든다고 한 추천 매물의 key("source:id"). recommendations에서 찾는다. 없으면 [].
- summary: 니즈를 20자 안팎 한 줄로 (예: "2,500만원 세단, 출퇴근용").
"""


def analyze(profile, conversation, recommendations, finance):
    data = {
        "profile": profile,
        "conversation": conversation,
        "recommendations": [{"key": f"{r['listing']['source']}:{r['listing']['id']}", "name": r["listing"]["name"],
                             "body_type": r["listing"]["body_type"], "price": r["listing"]["price"]} for r in recommendations],
        "finance": finance,
    }
    return llm.parse("needs_analysis", INSTRUCTIONS, data, Needs).model_dump()

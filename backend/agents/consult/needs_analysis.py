"""니즈 분석: 설문과 대화를 필수 조건, 모델 수준 니즈, 매물 수준 니즈로 정리한다."""

from backend import llm
from backend.schemas import Needs

INSTRUCTIONS = """너는 중고차 추천 시스템의 니즈 분석 에이전트다. 설문(profile), 화면 필터(screen_filters), 대화(conversation)를 보고 니즈를 정리한다.
이전 니즈가 있어도 대화 전체로 처음부터 다시 짠다. 금액 단위는 만원이다. 사용자가 조건을 바꾸거나 취소하면 마지막 말을 따른다.

- required(필수 조건)는 매물을 거르는 강한 제약을 한 문장씩 적은 목록이다. 사용자가 분명히 원하거나 싫다고 한 것만 넣고, 추론한 조건은 넣지 않는다.
  SQL 에이전트가 이 문장만 보고 SQL을 쓰므로 사용자가 말한 모델·세대·트림·제조사 이름과 기준을 빠짐없이 그대로 적는다.
  예: "모델: 쏘나타 디 엣지", "트림: 익스클루시브 이상", "국산차 제외(수입차만)", "제조사: 현대 제외", "디젤 제외", "무사고", "주행거리 5만km 이하", "2022년식 이후", "흰색"
  - 설문 car_types는 "차종: ..."으로 적는다. light → 경차, sedan → 소형차·준중형차·중형차·대형차, suv → SUV. 대화에서 차종을 바꾸면 대화를 따른다.
  - 가격은 넣지 않는다(price_target에 넣는다). 화면 필터에 이미 있는 조건은 다시 넣지 않는다.
  - "~면 좋겠다", "선호", "위주", "최신"처럼 바라는 정도면 required가 아니라 model_level이나 weights에 반영한다(예: "최신 모델 선호" → weights.year를 올림).
  - 모델을 정했으면 그 모델의 제조사·차종은 따로 넣지 않는다.
- price_target: 설문 price. 대화에서 가격을 다시 말하면 그 값. 둘 다 없으면 null.
- weights(0~1): 기본 price 0.2, value 0.15, year 0.15, mileage 0.15, accident 0.15, history 0.1, fuel 0.1.
  - usages에 commute나 long_distance가 있으면 fuel을 0.2로 올리고 prefer_fuels에 하이브리드를 넣는다.
  - weekend만 있으면(단거리·주말 위주) avoid_fuels에 디젤을 넣는다.
  - 오래 탈 생각이면 history와 accident를 올린다. 대화에서 중요하다고 한 항목도 올린다.
- prefer_fuels, avoid_fuels: 연료 값은 가솔린, 디젤, 하이브리드, 전기, LPG, 수소, PHEV
- model_level: 후보 모델을 고를 때 쓸 니즈를 짧은 문장 몇 개로. family면 "2열이 넓은 중형 이상", 출퇴근이면 "연비 좋은 차" 같은 것.
- age_group(연령대)은 model_level에 참고로 반영한다. 20s는 첫 차·유지비·디자인, 30s는 신혼·육아 대비 공간과 안전, 40s는 가족 공간·편의 사양, 50s·60s는 승차감·정숙성·고급감.
  연령대만으로 required에 조건을 넣지 않는다. 설문 차종·용도나 대화와 겹치면 그쪽을 따른다.
- rejected: 사용자가 마음에 안 든다고 한 추천 매물의 key("source:id"). recommendations에서 찾는다. 없으면 [].
- summary: 니즈를 20자 안팎 한 줄로 (예: "2,800만원 쏘나타 디 엣지 익스클루시브↑").
"""


def analyze(profile, conversation, recommendations, finance, filters):
    data = {
        "profile": profile,
        "screen_filters": filters,
        "conversation": conversation,
        "recommendations": [{"key": f"{r['listing']['source']}:{r['listing']['id']}", "name": r["listing"]["name"],
                             "body_type": r["listing"]["body_type"], "price": r["listing"]["price"]} for r in recommendations],
        "finance": finance,
    }
    return llm.parse("needs_analysis", INSTRUCTIONS, data, Needs).model_dump()

"""SQL 에이전트: SQL을 써서 매물 DB와 제원 DB를 조회한다. SELECT만 허용한다.

지금은 기본 구현이다. 추천 조회(find_listings)는 니즈를 코드로 SQL로 바꾸고, 매물 질문(answer)은 매물 행을 LLM에 주고 답하게 한다.
담당자가 LLM이 SQL을 쓰는 방식으로 바꿀 때도 입력과 출력은 그대로 둔다.
"""

import json

from backend import db, llm
from backend.schemas import Filters

ANSWER_INSTRUCTIONS = """너는 중고차 매물 정보를 설명하는 에이전트다. listing(매물 DB의 한 행)만 근거로 사용자의 질문(question)에 답한다.
- 금액은 만원, mileage는 km다. fair_price는 비슷한 차 기준 적정가, price_ratio는 가격 ÷ 적정가다.
- accident: 완전무사고, 단순교환무사고(외판 단순 교환), 사고. null이면 정보 없음.
- my_damage는 내차 피해 보험 처리 횟수, owner_changes는 소유자 수(1이면 1인 소유), usage_change 1은 렌트·영업용 이력.
- 값이 null이면 "정보 없음, 판매처에 확인 필요"라고 말한다. 없는 정보를 지어내지 않는다.
- 한국어 존댓말로 3~5문장.
"""


def build_sql(needs, models, price_limit, filters):
    """추천용 SELECT와 매개변수. 화면 필터 + 필수 조건 + 후보 모델 + 가격 범위."""
    where, params = db.filter_where(Filters(**filters))
    parts = [where[len(" WHERE "):]] if where else []
    required = needs["required"]

    def any_of(column, values, negate=False):
        parts.append(f"{column} {'NOT IN' if negate else 'IN'} ({', '.join('?' * len(values))})")
        params.extend(values)

    if required["body_types"]:
        any_of("body", required["body_types"])
    if required["exclude_fuels"]:
        any_of("fuel", required["exclude_fuels"], negate=True)
    if required["no_accident"]:
        parts.append("accident IN ('완전무사고', '단순교환무사고')")
    if required["max_mileage"]:
        parts.append("mileage <= ?")
        params.append(required["max_mileage"])
    if required["min_year"]:
        parts.append("year >= ?")
        params.append(required["min_year"])
    if models:
        any_of("model_group", models)
    if price_limit:
        parts.append("price <= ?")
        params.append(price_limit)
    sql = "SELECT * FROM listings" + (" WHERE " + " AND ".join(parts) if parts else "")
    return sql, params


def find_listings(session, needs, models, price_limit):
    """추천 후보 매물. 같은 니즈면 저장해 둔 SQL을 다시 써서 같은 매물이 나오게 한다."""
    cache_key = json.dumps([needs["required"], models, price_limit, session.filters], ensure_ascii=False, sort_keys=True)
    if cache_key not in session.sql:
        session.sql[cache_key] = build_sql(needs, models, price_limit, session.filters)
    sql, params = session.sql[cache_key]
    return db.select(sql, params)


def answer(question, listing):
    data = {"question": question, "listing": {k: v for k, v in listing.items() if k not in ("plate", "image_url")}}
    return llm.text("sql_agent", ANSWER_INSTRUCTIONS, data)

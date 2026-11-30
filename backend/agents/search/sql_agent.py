"""SQL 에이전트: SQL을 써서 매물 DB를 조회한다. SELECT만 허용한다.

추천 조회(find_listings): LLM이 필수 조건 문장을 WHERE 조건식으로 바꾸고, 코드가 화면 필터·후보 모델·가격 범위를 AND로 붙인다.
매물 질문(answer): 매물 행을 LLM에 주고 답하게 한다.
"""

import json
import re
import sqlite3
from functools import cache

from backend import db, llm, trace
from backend.schemas import Filters, SqlWhere

WHERE_INSTRUCTIONS = """너는 중고차 매물 DB의 SQL 에이전트다. 필수 조건(conditions)을 SQLite WHERE 조건식으로 바꾼다.
- 조건 하나마다 clauses에 하나씩 쓴다. condition은 조건 문장 그대로, sql은 그 조건의 조건식만(SELECT, WHERE, 세미콜론, 주석 없이).
  조건 하나를 여러 값으로 풀면 OR를 괄호로 묶는다. 코드가 clauses를 AND로 잇는다.
- 표 정의는 schema, 열의 실제 값은 values, 조건에 나온 모델의 세대와 세대별 매물 이름 예시는 models에 있다.
  값은 반드시 거기 있는 표기만 쓴다. 표기에 없는 말(예: 준대형)은 가장 가까운 실제 값으로 바꾼다.
- 모델은 model_group, 세대는 models에 있는 세대 이름으로 generation = 을 쓴다.
- 트림 등급(모던, 프리미엄, 익스클루시브, 인스퍼레이션 등)은 trim 열을 쓰지 말고 name LIKE로 거른다. trim 열에는 엔진만 적힌 매물이 많다.
  "익스클루시브 이상"처럼 등급 범위를 말하면 그 차의 등급 순서를 따져 해당하는 등급을 모두 OR로 넣는다.
- 색은 판매처마다 이름이 달라 color LIKE로 비슷한 이름을 OR로 넣는다. 주행거리는 km다. 가격 조건은 쓰지 않는다(코드가 붙인다).
- plan: 조건마다 어떤 열로 바꿨는지 짧게.
- previous가 있으면 지난번 조건식과 조건식마다 걸린 매물 수(rows)다. rows가 0이거나 error인 조건식은 values·models 표기와 다시 맞춰 고친다.
  표기가 맞는데도 그런 매물이 없으면 그대로 둔다.
"""

ANSWER_INSTRUCTIONS = """너는 중고차 매물 정보를 설명하는 에이전트다. listing(매물 DB의 한 행)만 근거로 사용자의 질문(question)에 답한다.
- 금액은 만원, mileage는 km다. fair_price는 비슷한 차 기준 적정가, price_ratio는 가격 ÷ 적정가다.
- accident: 완전무사고, 단순교환무사고(외판 단순 교환), 사고. null이면 정보 없음.
- my_damage는 내차 피해 보험 처리 횟수, owner_changes는 소유자 수(1이면 1인 소유), usage_change 1은 렌트·영업용 이력.
- 값이 null이면 "정보 없음, 판매처에 확인 필요"라고 말한다. 없는 정보를 지어내지 않는다.
- 한국어 존댓말로 3~5문장.
"""

UNSAFE = re.compile(r"--|/\*|;")


@cache
def column_values():
    """LLM이 값 표기를 맞추도록 주는 열별 실제 값. 색은 많은 순 40개."""
    def values(column, limit=100):
        return [r["v"] for r in db.select(f"SELECT {column} AS v, COUNT(*) AS n FROM listings WHERE {column} IS NOT NULL "
                                          f"GROUP BY {column} ORDER BY n DESC LIMIT {limit}")]
    years = db.select("SELECT MIN(year) AS low, MAX(year) AS high FROM listings")[0]
    return {"brand": values("brand"), "body": values("body"), "fuel": values("fuel"), "accident": values("accident"),
            "transmission": values("transmission"), "color": values("color", 40), "year": [years["low"], years["high"]]}


def model_hints(conditions):
    """조건에 나온 모델의 세대 목록과 세대별 매물 이름 예시. 트림 등급 표기를 보여 주려고 쓴다."""
    text = "".join(conditions).replace(" ", "").lower()
    hints = {}
    for row in db.select("SELECT DISTINCT model_group FROM listings WHERE model_group IS NOT NULL"):
        model = row["model_group"]
        if model.replace(" ", "").lower() not in text:
            continue
        names = db.select("SELECT generation, name, COUNT(*) AS n FROM listings WHERE model_group = ? "
                          "GROUP BY generation, name ORDER BY generation, n DESC", (model,))
        by_generation = {}
        for r in names:
            examples = by_generation.setdefault(r["generation"], [])
            if len(examples) < 10:
                examples.append(r["name"])
        hints[model] = by_generation
    return hints


def count(sql):
    return db.select(f"SELECT COUNT(*) AS n FROM listings WHERE {sql}")[0]["n"]


def check(clauses):
    """조건식마다 걸리는 매물 수를 센다. 실행되지 않으면 error를 단다."""
    checked = []
    for clause in clauses:
        sql = re.sub(r"(?is)^\s*where\s+", "", clause.sql.strip())
        if not sql:
            continue
        item = {"condition": clause.condition, "sql": sql}
        try:
            if UNSAFE.search(sql):
                raise ValueError("주석이나 세미콜론은 쓸 수 없습니다.")
            item["rows"] = count(f"({sql})")
        except (sqlite3.Error, ValueError) as error:
            item["error"] = str(error)
        checked.append(item)
    return checked


def write_where(conditions):
    """필수 조건 문장 → WHERE 조건식. 조건식마다 매물 수를 세 보고, 오류가 나거나 합쳐서 0대면 결과를 알려 주고 한 번 더 쓰게 한다."""
    if not conditions:
        return ""
    data = {"conditions": conditions, "schema": db.LISTINGS_SCHEMA, "values": column_values(), "models": model_hints(conditions)}
    for attempt in range(2):
        checked = check(llm.parse("sql_agent", WHERE_INSTRUCTIONS, data, SqlWhere).clauses)
        failed = any("error" in c for c in checked)
        where = " AND ".join(f"({c['sql']})" for c in checked)
        rows = None if failed else count(where) if where else None
        trace.log("sql_agent 조건 확인", {"clauses": checked, "rows": rows})
        if not failed and (rows or attempt == 1):  # 고쳐도 0대면 정말 없는 것으로 본다
            return where
        data["previous"] = {"clauses": checked, "rows": rows}
    raise ValueError(f"필수 조건을 SQL로 바꾸지 못했습니다: {conditions}")


def build_sql(where, models, price_limit, filters):
    """추천용 SELECT와 매개변수. 화면 필터 + 필수 조건(LLM) + 후보 모델 + 가격 범위."""
    screen, params = db.filter_where(Filters(**filters))
    parts = [screen[len(" WHERE "):]] if screen else []
    if where:
        parts.append(f"({where})")
    if models:
        parts.append(f"model_group IN ({', '.join('?' * len(models))})")
        params.extend(models)
    if price_limit:
        parts.append("price <= ?")
        params.append(price_limit)
    return "SELECT * FROM listings" + (" WHERE " + " AND ".join(parts) if parts else ""), params


def find_listings(session, needs, models, price_limit):
    """추천 후보 매물. 같은 필수 조건이면 저장해 둔 WHERE 절을 다시 써서 같은 매물이 나오게 한다."""
    key = json.dumps(needs["required"], ensure_ascii=False)
    reused = key in session.sql
    if not reused:
        session.sql[key] = write_where(needs["required"])
    sql, params = build_sql(session.sql[key], models, price_limit, session.filters)
    rows = db.select(sql, params)
    trace.log("sql_agent 조회", {"required": needs["required"], "screen_filters": session.filters, "sql": sql,
                                "params": params, "reused": reused, "rows": len(rows)})
    return rows


def answer(question, listing):
    data = {"question": question, "listing": {k: v for k, v in listing.items() if k not in ("plate", "image_url")}}
    return llm.text("sql_agent", ANSWER_INSTRUCTIONS, data)

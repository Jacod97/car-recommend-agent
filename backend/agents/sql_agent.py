"""SQL 에이전트: 필수 조건 문장을 조건식으로 바꾸고, 리뷰를 보고 후보 모델을 정한다. 매물 질문에는 SQL로 답한다.

검색 SQL은 에이전트가 통째로 쓰지 않는다. 조건식 하나하나를 코드가 검사해 저장하고, 조건을 합치는 것은 db.assemble이 한다.
"""

import re
import sqlite3

from backend import db, llm, trace
from backend.config import ENOUGH, MODEL_RETRIES
from backend.schemas import Answer, Candidates, Clauses, Filters, NoteOutput, ReviewSearchArgs, SqlArgs
from backend.tools import review_search

COMPILE_INSTRUCTIONS = """너는 중고차 매물 DB의 SQL 에이전트다. 필수 조건 문장(conditions)마다 SQLite WHERE 조건식 하나를 쓴다.
- clauses에 조건마다 하나씩: id는 조건의 id, sql은 그 조건의 조건식만(SELECT, WHERE, 세미콜론, 주석 없이). 조건 하나를 여러 값으로 풀면 OR를 괄호로 묶는다. 코드가 조건식들을 AND로 잇는다.
- 표 정의는 schema, 열의 실제 값은 values, 조건에 나온 모델의 세대와 세대별 매물 이름 예시는 models에 있다. 값은 거기 있는 표기만 쓴다. 표기에 없는 말(예: 준대형)은 가장 가까운 실제 값으로 바꾼다.
- 국산·수입은 origin('국산', '수입'). 세단은 body IN ('소형차', '준중형차', '중형차', '대형차'). 모델은 model_group, 세대는 models에 있는 세대 이름으로 generation =.
- 트림 등급(모던, 프리미엄, 익스클루시브, 인스퍼레이션, 시그니처 등)은 trim 열이 아니라 name LIKE로 거른다. trim 열에는 엔진만 적힌 매물이 많다.
  "익스클루시브 이상"처럼 범위면 그 차의 등급 순서를 따져 해당하는 등급을 모두 OR로 넣는다.
- 색은 판매처마다 이름이 달라 color LIKE로 비슷한 이름을 OR로 넣는다. 주행거리(mileage)는 km, 가격(price)은 만원이다.
- "무사고"는 accident IN ('완전무사고', '단순교환무사고'), "완전무사고"는 accident = '완전무사고'다. 정보가 없는 매물(NULL)은 빠진다.
- 조건 문장에 적힌 것만 조건식에 넣는다. 다른 조건 문장의 내용을 끌어오지 않는다.
- previous가 있으면 지난번 조건식과 조건식마다 걸린 매물 수(rows)다. rows가 0이거나 error인 조건식은 values·models 표기와 다시 맞춰 고친다. 표기가 맞는데도 그런 매물이 없으면 그대로 둔다.
- plan: 조건마다 어떤 열로 바꿨는지 짧게.
"""

SELECT_INSTRUCTIONS = """너는 중고차 추천 시스템의 SQL 에이전트다. 모델 수준 니즈(needs.model_level)에 맞는 후보 모델을 catalog에서 3~6개 고른다.
- catalog는 지금 필수 조건·화면 필터·검색 예산으로 이미 거른 모델 목록이다(n은 매물 수). models의 model에는 catalog의 model 이름을 그대로 쓴다.
- review_hint는 니즈 문장으로 리뷰를 찾았을 때 많이 나온 모델과 문단 수다. 근거가 더 필요하면 review_search 도구로 찾는다(질의 문장, 모델).
- 니즈에 가장 잘 맞는 모델을 고르되, 같은 돈으로 살 수 있으면 한 급 위 모델도 하나쯤 넣는다. 매물 수(n)가 3대 미만인 모델은 피한다.
- needs.listing_level은 순위에 쓰는 선호라 모델을 고를 때는 참고만 한다.
- evidence: 모델마다 고른 근거 한 문장. 리뷰 근거가 있으면 그 내용을 쓴다.
- previous가 있으면 지난번 후보로 찾은 매물이 적었다(count). 후보를 넓혀 다시 고른다.
- reason: 전체를 이렇게 고른 이유 한 문장.
"""

NOTE_INSTRUCTIONS = """너는 중고차 매물 검색 결과를 보고 사용자에게 무엇을 제안할지 정하는 SQL 에이전트다. 지금 조건에 맞는 매물이 count대뿐이다. without은 조건을 하나씩 뺐을 때의 매물 수다.
- 조건을 몰래 풀지 않는다. 빼 보자고 제안할 조건을 without에서 1~2개 골라 suggestions에 제안할 순서대로 낸다(index는 without에서의 위치).
- 세부 조건(등급, 연료, 주행거리, 연식, 색, 사고 이력, 가격)부터 제안한다. 사용자가 직접 고른 모델·차종은 세부 조건으로 안 될 때만 마지막에 제안한다. 매물 수가 0인 항목은 고르지 않는다.
- label은 사용자에게 부를 짧은 이름이다("등급", "하이브리드", "완전무사고", "주행거리"). "조건"이라는 말은 붙이지 않는다. 문장은 코드가 쓴다.
"""

ANSWER_INSTRUCTIONS = """너는 중고차 매물 질문에 답하는 SQL 에이전트다. listings(대상 매물)와 run_sql 도구로 사용자의 질문(question)에 답한다.
- 같은 모델 시세 비교, 비슷한 매물 찾기, 화면 목록(screen_filters) 안에서 찾기가 필요하면 run_sql로 listings 표를 조회한다(SELECT 한 문장, 30행까지). 표 정의는 schema.
- 금액은 만원, mileage는 km다. fair_price는 비슷한 차 기준 적정가, price_ratio는 가격 ÷ 적정가다.
- accident: 완전무사고, 단순교환무사고(외판 단순 교환), 사고. null이면 정보 없음. my_damage는 내차 피해 보험 처리 횟수, owner_changes는 소유자 수(1이면 1인 소유), usage_change 1은 렌트·영업용 이력.
- 값이 null이면 "정보 없음, 판매처에 확인 필요"라고 말한다. 없는 정보를 지어내지 않는다.
- 추천 번호(rank)가 있는 매물은 "1번 차"처럼 그 번호로 부른다. 한국어 존댓말 3~5문장.
"""

REVIEW_TOOL = llm.tool("review_search", ReviewSearchArgs, "리뷰·커뮤니티 문단 검색: 질의 문장과 모델 → 관련 문단(모델 태그, 제목, 본문)",
                       lambda query, model: review_search.search(query, [model] if model else None, k=6))


def model_hints(conditions):
    """조건에 나온 모델의 세대 목록과 세대별 매물 이름 예시. 트림 등급 표기를 보여 주려고 쓴다."""
    text = "".join(conditions).replace(" ", "").lower()
    hints = {}
    for model in db.models():
        if model.replace(" ", "").lower() not in text:
            continue
        by_generation = {}
        for r in db.select("SELECT generation, name, COUNT(*) AS n FROM listings WHERE model_group = ? "
                           "GROUP BY generation, name ORDER BY generation, n DESC", (model,)):
            examples = by_generation.setdefault(r["generation"], [])
            if len(examples) < 10:
                examples.append(r["name"])
        hints[model] = by_generation
    return hints


def _check(clause):
    item = {"id": clause.id, "sql": clause.sql}
    try:
        item["sql"] = db.check_fragment(clause.sql)
        item["rows"] = db.count(f" WHERE ({item['sql']})")
    except (sqlite3.Error, ValueError) as error:
        item["error"] = str(error)
    return item


def compile_conditions(conditions):
    """새 필수 조건 [{id, text}] → ({id: (조건식, 매물 수)}, 바꾸지 못한 조건 목록). 오류나 0대인 조건식은 한 번 더 쓰게 한다."""
    texts = [c["text"] for c in conditions]
    data = {"conditions": [{"id": c["id"], "text": c["text"]} for c in conditions], "schema": db.LISTINGS_SCHEMA,
            "values": db.column_values(), "models": model_hints(texts)}
    ids = {c["id"] for c in conditions}
    done = {}
    for attempt in range(2):
        out = llm.parse("sql_agent", COMPILE_INSTRUCTIONS, data, Clauses)
        checked = [_check(c) for c in out.clauses if c.id in ids]
        trace.log("sql_agent 조건식 확인", {"clauses": checked})
        for item in checked:
            if "error" not in item and (item["rows"] or attempt == 1):  # 고쳐도 0대면 정말 없는 것으로 본다
                done[item["id"]] = (item["sql"], item["rows"])
        if all(i in done for i in ids):
            break
        data["previous"] = {"clauses": checked}
    failed = [c for c in conditions if c["id"] not in done]
    return done, failed


def select_models(needs, catalog, count_with):
    """후보 모델 고르기. count_with(모델 목록) → 그 후보로 찾은 매물 수. 적으면 넓혀 다시 고른다(MODEL_RETRIES번까지)."""
    texts = [m["text"] for m in needs["model_level"]]
    names = {m["model"] for m in catalog}
    data = {
        "needs": {"hard": [h["text"] for h in needs["hard"]], "model_level": texts,
                  "listing_level": [m["text"] for m in needs["listing_level"]]},
        "catalog": catalog[:120],
        "review_hint": review_search.model_counts(" ".join(texts), models=list(names)),
    }
    best = None
    for attempt in range(MODEL_RETRIES + 1):
        out = llm.parse("sql_agent", SELECT_INSTRUCTIONS, data, Candidates, tools=[REVIEW_TOOL], max_rounds=2)
        picks = list({m.model: m for m in out.models if m.model in names}.values())
        count = count_with([m.model for m in picks]) if picks else 0
        trace.log("sql_agent 후보 모델", {"models": [m.model for m in picks], "count": count,
                                       "invalid": [m.model for m in out.models if m.model not in names]})
        if picks and (best is None or count > best[1]):
            best = ([m.model_dump() for m in picks], count, out.reason)
        if picks and count >= ENOUGH:
            break
        data["previous"] = {"models": [m.model for m in picks], "count": count}
    if best is None:
        return {"list": [], "reason": "후보 모델을 고르지 못해 모델로 좁히지 않았습니다.", "for": texts}
    return {"list": best[0], "reason": best[2], "for": texts}


def write_note(needs, count, without):
    """매물이 적거나 없을 때 사용자에게 전할 말. 무엇을 제안할지는 에이전트가, 숫자와 문장은 코드가 정한다."""
    data = {"count": count, "conditions": [h["text"] for h in needs["hard"]],
            "without": [{"index": i, "text": w["text"], "count": w["count"]} for i, w in enumerate(without)]}
    out = llm.parse("sql_agent", NOTE_INSTRUCTIONS, data, NoteOutput)
    picks = []
    for s in out.suggestions:
        if 0 <= s.index < len(without) and without[s.index]["count"] > 0 and s.index not in [p[0] for p in picks]:
            picks.append((s.index, s.label.removesuffix("조건").strip() or without[s.index]["text"]))
    options = ", ".join(f"{label} 조건을 빼면 {without[i]['count']}대" for i, label in picks[:2])
    if count == 0:
        return f"말씀하신 조건으로는 매물이 없어요. {options}가 있는데 어떻게 할까요?" if options else \
            "말씀하신 조건으로는 매물이 없어요. 어떤 조건을 넓혀 볼까요?"
    return f"말씀하신 조건으로는 {count}대뿐이라 이 매물로 추천드릴게요." + (f" {options}까지 볼 수 있어요." if options else "")


def _run_sql(sql):
    result = db.run_query(sql, limit=30)
    for row in result["data"]:
        for k in ("plate", "image_url", "url", "first_reg", "previous_price", "first_seen_on"):
            row.pop(k, None)
    return result


SQL_TOOL = llm.tool("run_sql", SqlArgs, "listings 표를 조회하는 SELECT 한 문장 실행 → 행 수와 앞쪽 30행", _run_sql)


def _inline(where, params):
    """매개변수를 채운 WHERE 절. 에이전트가 화면 목록 조건을 그대로 SQL에 쓸 수 있게 준다."""
    values = iter(params)
    return re.sub(r"\?", lambda _: _literal(next(values)), where)


def _literal(value):
    """SQL 값 표기: 문자열은 작은따옴표로 감싸고 안의 작은따옴표는 두 번 쓴다."""
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    return "NULL" if value is None else str(value)


def answer(question, listings, filters):
    """매물 질문(질문 모드). listings: [(추천 번호 또는 None, 매물 행)]."""
    shown = [{"rank": rank, **{k: v for k, v in row.items() if k not in ("plate", "image_url", "url", "first_reg")}}
             for rank, row in listings]
    where, params = db.filter_where(Filters(**filters)) if filters else ("", [])
    data = {"question": question, "listings": shown, "screen_filters": filters,
            "screen_where": _inline(where, params) if where else None, "schema": db.LISTINGS_SCHEMA}
    return llm.parse("sql_agent", ANSWER_INSTRUCTIONS, data, Answer, tools=[SQL_TOOL], max_rounds=3).text

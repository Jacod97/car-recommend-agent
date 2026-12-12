"""LangGraph 그래프: 커뮤니케이터 → 라우터(코드) → 다시 돌 노드. 사용자 입력 한 건을 처리하는 진입점 handle()도 여기 둔다.

설계는 docs/updated-agent-design.md. 라우터는 커뮤니케이터의 수정을 상태에 적용한 뒤 전후를 비교해 다시 돌 노드를 정한다.
턴이 끝까지 성공했을 때만 세션에 저장하므로, 중간에 실패한 턴은 상태에 남지 않는다.
"""

import copy
from typing import TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from backend import db, trace
from backend.agents import communicator, financial_planner, review, sql_agent
from backend.agents.recommend import recommender, shortlist
from backend.config import ENOUGH, FEW, PRICE_SEARCH_RATIO
from backend.schemas import Filters
from backend.tools import finance, scoring
from backend.tools import limits as soft_limits

PIPELINE = ["finance", "sql", "shortlist", "recommend"]
FINANCE_FIELDS = ("annual_salary", "fixed_expense_monthly", "cash")
SAVED = ["profile", "filters", "needs", "budget", "limits", "models", "search", "shortlist", "picks", "next_id", "pending"]
TITLE_LENGTH = 20


class State(TypedDict, total=False):
    profile: dict
    filters: dict
    needs: dict              # hard [{id, text, sql, rows, source}], model_level, listing_level [{id, text, source}], rejected
    budget: dict             # user, user_source, notes, proceed, declined, agent(재무 판단), search(검색 예산)
    limits: dict             # 대화에서 말한 숫자 기준 {mileage_max, year_min, year_max}. 화면 필터의 숫자 항목과 합쳐 넓게 본다
    models: dict | None      # 후보 모델 {list: [{model, evidence}], reason, for: 고를 때의 모델 수준 니즈}
    search: dict | None      # {count, note, without, price_limit, models}
    shortlist: dict | None   # {criteria, reason, items: [{key, score}]}
    picks: list              # [{rank, key, reason, name, price}]
    next_id: int
    pending: list            # 바뀌었지만 아직 추천에 반영하지 않은 것 (질문 턴이나 되묻기로 끝난 턴)
    conversation: list       # 에이전트에 넘기는 최근 대화
    turn: dict               # 이번 턴: 입력, 의도, 바뀐 것, 남은 노드, 답변


def new_state():
    return {"profile": {}, "filters": {}, "needs": {"hard": [], "model_level": [], "listing_level": [], "rejected": []},
            "budget": {"user": None, "notes": [], "proceed": False, "declined": False, "agent": None, "search": None},
            "limits": {}, "models": None, "search": None, "shortlist": None, "picks": [], "next_id": 1, "pending": []}


def progress(text):
    """지금 하는 일을 화면에 알린다 (POST /chat/stream의 progress 이벤트)."""
    get_stream_writer()({"progress": text})


def search_budget(budget):
    """검색 예산: 희망 가격과 재무 판단 예산 중 높은 쪽. 한쪽만 있으면 그 값, 둘 다 없으면 None.
    재무 판단이 무리(unaffordable)면 재무 플래너가 정한, 먼저 보여 줄 가격대를 쓴다."""
    agent = budget.get("agent") or {}
    if agent.get("stance") == "unaffordable" and agent.get("budget"):
        return agent["budget"]
    values = [v for v in (budget.get("user"), agent.get("budget")) if v]
    return max(values) if values else None


def search_price_limit(budget):
    """검색 가격 상한: 검색 예산의 1.2배. 무리라는 판단 뒤에 보는 매물은 검색 예산 이하만 본다."""
    if not budget["search"]:
        return None
    unaffordable = (budget.get("agent") or {}).get("stance") == "unaffordable"
    return round(budget["search"] * (1 if unaffordable else PRICE_SEARCH_RATIO))


def soft(state):
    """지금 걸린 숫자 기준: 화면 필터의 숫자 항목 + 대화에서 말한 숫자 기준 (tools/limits.py)."""
    return soft_limits.merge(state["filters"], state.get("limits"))


# 라우터 (코드)


def changes(before, after, turn):
    """수정을 적용한 전후를 비교해 바뀐 종류를 낸다."""
    def texts(s, kind):
        return sorted(i["text"] for i in s["needs"][kind])

    found = set()
    if turn.get("finance_changed") or before["budget"].get("user") != after["budget"].get("user") \
            or before["budget"].get("notes", []) != after["budget"].get("notes", []):
        found.add("finance")
    if after["budget"].get("proceed") and not before["budget"].get("proceed"):
        found.add("proceed")
    if texts(before, "hard") != texts(after, "hard"):
        found.add("hard")
    if turn.get("filters_changed"):
        found.add("filters")
    for kind in ("model_level", "listing_level"):
        if texts(before, kind) != texts(after, kind):
            found.add(kind)
    if before["needs"]["rejected"] != after["needs"]["rejected"]:
        found.add("rejected")
    if (before.get("limits") or {}) != (after.get("limits") or {}):
        found.add("limits")
    return found


def route(intent, found, state):
    """의도와 바뀐 것 → 이번 턴에 돌 노드 목록. 여러 가지가 바뀌면 가장 앞 노드부터 돈다."""
    if intent in ("chat", "clarify"):
        return ["reply"]
    if intent == "model_question":
        return ["review"]
    if intent == "listing_question":
        return ["listing"]
    has_salary = state["profile"].get("annual_salary") is not None
    if "finance" in found and has_salary:
        start = "finance"
    elif found & {"finance", "proceed", "hard", "filters", "model_level", "limits"}:
        start = "sql"
    elif "listing_level" in found and state.get("search"):
        start = "shortlist"
    elif "rejected" in found and state.get("shortlist"):
        return ["rescore", "recommend"]
    elif has_salary and state["budget"].get("agent") is None:  # 바뀐 것이 없으면 아직 돌지 않은 노드부터
        start = "finance"
    elif not state.get("search"):
        start = "sql"
    elif not state.get("shortlist"):
        start = "shortlist"
    else:
        start = "recommend"
    plan = PIPELINE[PIPELINE.index(start):]
    budget = state["budget"]
    if not has_budget(state) and not budget.get("declined") and not budget.get("asked"):
        return ["ask_budget"]  # 희망 가격도 연봉도 가격 상한도 없으면 검색 전에 한 번 묻는다
    agent = budget.get("agent") or {}
    if start != "finance" and agent.get("stance") == "unaffordable" and not budget.get("proceed"):
        return ["unaffordable"]  # 무리라는 판단 뒤 그래도 보겠다는 말 없이 추천을 원하면 다시 확인한다
    return plan


def has_budget(state):
    """예산을 정할 정보가 있는지: 희망 가격, 연봉, 가격 상한(필수 조건이나 화면 필터) 중 하나."""
    return bool(state["budget"].get("user") or state["profile"].get("annual_salary") is not None
                or soft(state).get("price_max")
                or any("price" in (i.get("sql") or "") or "가격" in i["text"] for i in state["needs"]["hard"]))


def finish(state, update=None, *, text, type, recommendations=None, citations=None):
    """턴을 끝낸다. 추천이나 검색 결과로 끝나면 바뀐 것을 모두 반영했으므로 pending을 비운다."""
    turn = {**state["turn"], "reply": text, "type": type, "recommendations": recommendations or [], "citations": citations or []}
    update = {**(update or {}), "turn": turn}
    if type == "recommendation":
        update["pending"] = []
    return Command(goto=END, update=update)


def advance(state, current, update):
    plan = state["turn"]["plan"]
    rest = plan[plan.index(current) + 1:]
    return Command(goto=rest[0] if rest else END, update=update)


# 노드


def communicator_node(state):
    turn = state["turn"]
    if turn.get("message") or turn.get("profile_submitted"):
        progress("질문 파악 중")
        out = communicator.run(state)
    else:  # 화면에서 조건만 바꾸고 바로 다시 추천해 달라고 함
        progress("바꾼 조건 반영 중")
        out = communicator.filters_only()
    needs, budget, limits, next_id = communicator.apply(state, out)
    if state["profile"].get("annual_salary") is None:
        budget["agent"] = None  # 연봉을 모르면 재무 판단이 없다
    found = changes(state["turn"]["before"], {"needs": needs, "budget": budget, "limits": limits}, state["turn"])
    found |= set(state.get("pending") or [])  # 지난 턴에 바뀌고 아직 추천에 반영하지 않은 것
    if any(c.get("sql") is None for c in needs["hard"]):
        found.add("hard")  # 조건식이 아직 없는 필수 조건 (설문을 다시 보내 새로 들어온 조건 등)
    plan = route(out.intent, found, {**state, "needs": needs, "budget": budget, "limits": limits})
    turn = {**state["turn"], "intent": out.intent, "target_model": out.target_model, "target_topic": out.target_topic,
            "target_ranks": out.target_ranks,
            "reply": out.reply, "changes": sorted(found), "plan": plan}
    trace.log("라우터", {"intent": out.intent, "changes": sorted(found), "plan": plan,
                       "needs": {k: [i["text"] for i in needs[k]] for k in ("hard", "model_level", "listing_level")},
                       "rejected": needs["rejected"], "budget": {k: budget.get(k) for k in ("user", "notes", "proceed")},
                       "limits": limits})
    return Command(goto=plan[0], update={"needs": needs, "budget": budget, "limits": limits, "next_id": next_id, "turn": turn,
                                         "pending": sorted(found)})


def finance_node(state):
    progress("예산 계산 중")
    first = state["budget"].get("agent") is None
    budget = {**state["budget"], "agent": financial_planner.run(state["profile"], state["budget"])}
    agent = budget["agent"]
    trace.log("재무 판단", agent)
    update = {"budget": budget}
    if first and agent:  # 예산 계산식은 처음 정할 때 한 번만 보여 준다. 그 뒤로는 사용자가 말해서 바뀐다
        update["turn"] = {**state["turn"], "budget_notice": finance.explain(state["profile"], agent, budget.get("user"))}
    if agent and agent["stance"] == "unaffordable" and not budget.get("proceed"):
        return finish({**state, **update}, update, text=agent["reason"], type="clarification")
    return advance(state, "finance", update)


def unaffordable_node(state):
    reason = state["budget"]["agent"]["reason"]
    return finish(state, text=f"{reason} 그래도 매물을 보시겠어요?", type="clarification")


def ask_budget_node(state):
    return finish(state, {"budget": {**state["budget"], "asked": True}}, type="clarification",
                  text="예산은 어느 정도 생각하세요? 정해 둔 금액이 없으면 그렇다고 말씀해 주셔도 돼요.")


def _base(state, needs=None, price_limit=None):
    """검색 조건. 화면 필터의 숫자 항목은 딱 자르지 않고 대화의 숫자 기준과 합쳐 넓힌 조건식으로 건다."""
    needs = needs or state["needs"]
    filters = {k: v for k, v in state["filters"].items() if k not in soft_limits.FIELDS}
    return {"filters": Filters(**filters), "conditions": [c["sql"] for c in needs["hard"] if c.get("sql")],
            "limits": soft_limits.search_conditions(soft(state)), "price_limit": price_limit, "rejected": needs["rejected"]}


def _choose_models(state, needs, base, count_with, found):
    texts = [m["text"] for m in needs["model_level"]]
    if not texts:
        return {"list": [], "reason": "모델 수준 니즈가 없어 조건에 맞는 모든 모델에서 찾습니다.", "for": []}
    catalog = db.catalog(*db.assemble(**base))
    if len(catalog) <= 2 or sum(m["n"] for m in catalog) < ENOUGH:
        return {"list": [], "reason": "조건에 맞는 모델이나 매물이 적어 모델로 좁히지 않습니다.", "for": texts}
    current = state.get("models")
    if current and current["list"] and sorted(current["for"]) == sorted(texts) and "model_level" not in found:
        if count_with([m["model"] for m in current["list"]]) >= ENOUGH:
            return current  # 필수 조건이나 화면 필터만 바뀌었고 기존 후보로 충분하면 그대로 쓴다
    progress("후보 모델 선정 중")
    return sql_agent.select_models(needs, catalog, count_with)


def _relax(base, names, needs, filters, chat_limits):
    """조건을 하나씩 뺐을 때의 매물 수."""
    result = []
    for c in needs["hard"]:
        others = [x["sql"] for x in needs["hard"] if x["id"] != c["id"]]
        result.append({"id": c["id"], "text": c["text"], "count": db.count(*db.assemble(**{**base, "conditions": others}, models=names))})
    if names:
        result.append({"text": "후보 모델 제한 없이", "count": db.count(*db.assemble(**base))})
    if base["price_limit"]:
        result.append({"text": f"검색 가격 {base['price_limit']:,}만원 이하 조건 없이",
                       "count": db.count(*db.assemble(**{**base, "price_limit": None}, models=names))})
    if filters:
        without_screen = {**base, "filters": None, "limits": soft_limits.search_conditions(chat_limits or {})}
        result.append({"text": "화면 필터 없이", "count": db.count(*db.assemble(**without_screen, models=names))})
    return result


def sql_node(state):
    needs, budget = copy.deepcopy(state["needs"]), dict(state["budget"])
    found = set(state["turn"]["changes"])
    budget["search"] = search_budget(budget)
    price_limit = search_price_limit(budget)

    new = [c for c in needs["hard"] if not c.get("sql")]
    if new:
        progress("조건 정리 중")
        done, failed = sql_agent.compile_conditions(new)
        for c in needs["hard"]:
            if c["id"] in done:
                c["sql"], c["rows"] = done[c["id"]]
        if failed:
            needs["hard"] = [c for c in needs["hard"] if c["id"] not in {f["id"] for f in failed}]
            names = ", ".join(f"'{f['text']}'" for f in failed)
            return finish(state, {"needs": needs, "budget": budget},
                          text=f"{names} 조건은 검색에 넣지 못했어요. 조금 다르게 말씀해 주시겠어요?", type="clarification")

    base = _base(state, needs, price_limit)

    def count_with(names):
        return db.count(*db.assemble(**base, models=names))

    models = _choose_models(state, needs, base, count_with, found)
    names = [m["model"] for m in models["list"]]
    progress("매물 검색 중")
    count = count_with(names)
    note = without = None
    if count < FEW:
        without = _relax(base, names, needs, state["filters"], state.get("limits"))
        note = sql_agent.write_note(needs, count, without)
    search = {"count": count, "note": note, "without": without, "price_limit": price_limit, "models": names}
    trace.log("검색", {"conditions": [(c["text"], c["sql"], c["rows"]) for c in needs["hard"]], "models": names,
                     "price_limit": price_limit, "count": count, "note": note})
    update = {"needs": needs, "budget": budget, "models": models, "search": search, "shortlist": None}
    if count == 0:
        return finish(state, {**update, "picks": []}, text=note, type="recommendation")
    return advance(state, "sql", update)


def _fetch(state):
    search = state["search"]
    return db.find(*db.assemble(**{**_base(state, price_limit=search["price_limit"])}, models=search["models"]))


def _shortlist_update(state, criteria, reason, top):
    return {"shortlist": {"criteria": criteria, "reason": reason, "items": [{"key": db.key(r), "score": r["score"]} for r in top]}}


def shortlist_node(state):
    progress("점수 계산 중")
    rows = _fetch(state)
    criteria, reason = shortlist.run(rows, state["needs"], state["budget"], soft(state))
    top = scoring.rank(rows, criteria, state["needs"]["rejected"], soft(state))
    trace.log("선별", {"criteria": criteria, "reason": reason, "top": [(db.key(r), r["name"], r["price"], r["score"]) for r in top]})
    if not top:
        return finish(state, text="조건에 맞는 매물을 모두 보여 드렸어요. 조건을 바꿔 볼까요?", type="recommendation")
    return advance(state, "shortlist", _shortlist_update(state, criteria, reason, top))


def rescore_node(state):
    """거절 매물만 빼고, 저장된 점수 기준으로 다시 줄 세운다. LLM을 부르지 않는다."""
    progress("다시 고르는 중")
    rows = _fetch(state)
    old = state["shortlist"]
    top = scoring.rank(rows, old["criteria"], state["needs"]["rejected"], soft(state))
    if not top:
        return finish(state, text="조건에 맞는 매물을 모두 보여 드렸어요. 조건을 바꿔 볼까요?", type="recommendation")
    return advance(state, "rescore", _shortlist_update(state, old["criteria"], old["reason"], top))


def recommend_node(state):
    progress("추천 이유 정리 중")
    items = state["shortlist"]["items"]
    rows = db.get_by_keys([i["key"] for i in items])
    ordered = [{**rows[i["key"]], "score": i["score"]} for i in items if i["key"] in rows]
    limits = soft(state)
    text, picks = recommender.run(ordered, state["needs"], state["budget"], state["profile"], (state.get("search") or {}).get("note"),
                                  limits)
    by_key = {db.key(r): r for r in ordered}
    recommendations = [{"rank": p["rank"], "listing": db.to_listing(by_key[p["key"]]), "reason": p["reason"],
                        "exceeds": recommender.exceeds(by_key[p["key"]], limits, state["budget"])} for p in picks]
    stored = [{**p, "name": by_key[p["key"]]["name"], "price": by_key[p["key"]]["price"]} for p in picks]
    return finish(state, {"picks": stored}, text=text, type="recommendation", recommendations=recommendations)


def review_node(state):
    progress("후기 검색 중")
    turn = state["turn"]
    text, citations = review.answer(turn.get("target_model"), turn.get("target_topic"), turn.get("message") or "")
    return finish(state, text=text, type="answer", citations=citations)


def listing_node(state):
    turn = state["turn"]
    by_rank = {p["rank"]: p["key"] for p in state.get("picks", [])}
    targets = [(r, by_rank[r]) for r in dict.fromkeys(turn.get("target_ranks") or []) if r in by_rank]
    if turn.get("selected_listing"):
        key = f"{turn['selected_listing']['source']}:{turn['selected_listing']['id']}"
        targets.insert(0, (next((r for r, k in by_rank.items() if k == key), None), key))
    rows = db.get_by_keys([k for _, k in targets])
    listings = [(rank, rows[k]) for rank, k in targets if k in rows]
    if not listings and not state["filters"]:
        return finish(state, text="어떤 매물이 궁금하신지 추천 번호나 매물을 골라 알려 주세요.", type="clarification")
    progress("매물 정보 확인 중")
    return finish(state, text=sql_agent.answer(turn.get("message"), listings, state["filters"]), type="answer")


def reply_node(state):
    turn = state["turn"]
    text = turn.get("reply") or "원하는 가격, 차종, 용도를 말씀해 주시면 매물을 골라 드릴게요."
    return finish(state, text=text, type="clarification" if turn["intent"] == "clarify" else "answer")


NODES = {"communicator": communicator_node, "finance": finance_node, "unaffordable": unaffordable_node,
         "ask_budget": ask_budget_node, "sql": sql_node,
         "shortlist": shortlist_node, "rescore": rescore_node, "recommend": recommend_node, "review": review_node,
         "listing": listing_node, "reply": reply_node}


def build():
    graph = StateGraph(State)
    targets = tuple(name for name in NODES if name != "communicator") + (END,)
    for name, node in NODES.items():
        graph.add_node(name, node, destinations=targets)
    graph.add_edge(START, "communicator")
    return graph.compile()


APP = build()


# 진입점


def handle(session, request):
    """request: schemas.ChatRequest. AssistantMessage(dict)를 돌려준다. 실패하면 세션을 이 턴 전으로 되돌린다."""
    saved = copy.deepcopy({"state": session.state, "messages": session.messages, "active": session.active_recommendations,
                           "title": session.title, "updated_at": session.updated_at})
    try:
        return _handle(session, request)
    except Exception:
        session.state, session.messages, session.active_recommendations = saved["state"], saved["messages"], saved["active"]
        session.title, session.updated_at = saved["title"], saved["updated_at"]
        raise


def _handle(session, request):
    trace.log(f"턴 시작 (상담 {session.session_id[:8]})", request.model_dump(exclude_none=True, mode="json"))
    state = copy.deepcopy(session.state)
    turn = {"message": request.message, "profile_submitted": request.profile is not None,
            "selected_listing": request.selected_listing.model_dump() if request.selected_listing else None,
            "before": {"needs": copy.deepcopy(state["needs"]), "budget": copy.deepcopy(state["budget"]),
                       "limits": copy.deepcopy(state.setdefault("limits", {}))}}
    if request.filters is not None:
        filters = request.filters.model_dump(exclude_defaults=True)
        turn["filters_changed"] = filters != state["filters"]
        for name in soft_limits.FIELDS:  # 화면에서 새로 바꾼 숫자 항목은 대화에서 말한 같은 항목보다 앞선다
            if filters.get(name) is not None and filters.get(name) != state["filters"].get(name):
                state["limits"].pop(name, None)
        state["filters"] = filters
        if turn["filters_changed"]:  # 검색 조건을 바꾸면 현재 추천을 비운다
            session.active_recommendations, state["picks"] = [], []
    if request.profile is not None:  # 설문을 다시 보내면 지난 설문에서 옮긴 니즈를 지우고 새로 옮긴다
        profile = request.profile.model_dump()
        turn["finance_changed"] = any(profile.get(k) != state["profile"].get(k) for k in FINANCE_FIELDS)
        state["profile"] = profile
        for kind in ("hard", "model_level", "listing_level"):
            state["needs"][kind] = [i for i in state["needs"][kind] if i.get("source") != "profile"]
        if profile.get("price"):  # 설문의 희망 가격은 그대로 옮기면 되는 값이라 코드가 넣는다
            state["budget"]["user"], state["budget"]["user_source"] = profile["price"], "profile"
        elif state["budget"].get("user_source") == "profile":
            state["budget"]["user"] = None
    if request.message:
        session.add_message("user", request.message)
    state["conversation"] = session.conversation()[-10:]
    state["turn"] = turn

    final = state
    for mode, chunk in APP.stream(state, stream_mode=["custom", "values"]):
        if mode == "custom":
            session.progress(chunk["progress"])
        else:
            final = chunk
    out = final["turn"]
    session.state = {k: final[k] for k in SAVED}

    recommendations = out["recommendations"] if out["type"] == "recommendation" else []
    if out["type"] == "recommendation":
        session.active_recommendations = recommendations
    if session.title == "새 상담":
        budget = final["budget"].get("user")
        summary = " · ".join([i["text"] for i in final["needs"]["hard"]][:2] + ([f"{budget:,.0f}만원"] if budget else []))
        title = request.message or (f"{summary} 상담" if summary else "추천 상담")
        session.title = title if len(title) <= TITLE_LENGTH else title[:TITLE_LENGTH] + "…"
    message = session.add_message("assistant", out["reply"], type=out["type"], recommendations=recommendations,
                                  citations=out["citations"], budget_notice=out.get("budget_notice"))
    trace.log(f"답변 ({out.get('intent')} → {out['type']}, 노드 {out.get('plan')})", {
        "text": out["reply"],
        "recommendations": [{"rank": r["rank"], "key": f"{r['listing']['source']}:{r['listing']['id']}", "name": r["listing"]["name"],
                             "price": r["listing"]["price"], "reason": r["reason"]} for r in recommendations],
    })
    return message

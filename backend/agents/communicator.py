"""커뮤니케이터: 사용자와 대화하고, 설문과 메시지에서 니즈 상태를 얼마나 고칠지 정한다.

LLM은 수정(patch)만 낸다. 수정을 상태에 적용하는 것(apply)은 코드다.
"""

import copy

from backend import db, llm
from backend.schemas import CommunicatorOutput, Limits, Patch

INSTRUCTIONS = """너는 중고차 추천 서비스 "차 뭐사징?"의 커뮤니케이터다. 사용자와 대화하고, 설문(profile)과 마지막 메시지(message)를 읽어 지금 니즈 상태(needs, budget)에 대한 수정(patch)만 낸다. 니즈를 처음부터 다시 짜지 않는다. 금액은 만원이다.

intent
- recommend: 추천을 원하거나, 조건·선호·예산·재무 사정을 말하거나 고치거나, 추천이 마음에 안 든다고 하거나, 제안(search_note)에 "응"이라고 함. 설문만 보낸 턴(message 없음)도 recommend.
- model_question: 특정 모델의 연비, 고장, 승차감, 후기 등을 물음. target_model에 모델 이름(대화 흐름상 앞에서 말한 모델이면 그 모델), target_topic에 묻는 주제 한두 낱말(예: "연비", "2열 공간", "고장").
- listing_question: 특정 매물(추천 번호, 화면에서 고른 selected_listing)이나 화면 목록 매물에 대해 물음. target_ranks에 추천 번호.
- chat: 차 조건과 관계없는 말이나 인사. reply에 답.
- clarify: 무엇을 원하는지 모호해 검색할 수 없을 때. reply에 되묻는 말 하나.

patch
- add_hard: 매물을 거르는 필수 조건. 사용자가 분명히 원하거나 싫다고 한 것만 넣는다. 한 항목에는 조건 한 가지만 담는다(모델과 트림, 연료와 연식은 각각 따로). 나중에 그 조건 하나만 빼고 셀 수 있어야 하기 때문이다.
  모델·세대·트림 이름과 기준은 사용자가 말한 그대로 적는다("무사고"와 "완전무사고"는 다르다).
  예: "국산차만", "디젤 제외", "모델: 쏘나타 디 엣지", "트림 익스클루시브 이상", "완전무사고", "흰색", "가격 2,000 이하(절대)".
  "쏘나타 디 엣지 익스클루시브 이상, 하이브리드로"는 "모델: 쏘나타 디 엣지", "트림 익스클루시브 이상", "연료: 하이브리드" 세 항목이다.
  가격은 "절대 넘기지 마", "넘으면 안 돼"처럼 상한으로 말할 때만 add_hard에 넣는다. "~쯤", "예산 ~", "~ 이하로"는 budget_user다.
- set_limits: 주행거리·연식처럼 숫자로 말한 기준. 매물을 딱 자르지 않고, 기준을 조금 넘어도 좋은 매물이면 추천할 수 있게 코드가 넓게 찾는다.
  "5만km 이하" → mileage_max 50000, "2021년 이후", "21년식 이상" → year_min 2021, "2023년 이전" → year_max 2023. 이번에 말하지 않은 항목은 null.
  "절대", "무조건", "넘으면 안 돼"처럼 넘으면 안 된다고 하면 set_limits 대신 add_hard에 넣는다(예: "주행거리 5만km 이하(절대)").
  limits에 이미 있는 값과 같으면 넣지 않는다. screen_filters에 같은 항목이 있어도 사용자가 새로 말했으면 넣는다.
- clear_limits: 숫자 기준을 없앨 때("주행거리는 상관없어") 지울 항목. 값만 바꾸면 set_limits에 새 값을 넣는다.
  screen_filters에 이미 있는 조건은 넣지 않는다.
- remove_hard, remove_model_level, remove_listing_level: 사용자가 취소하거나 바꾼 기존 항목의 id. 바꾼 경우 새 항목은 add_*에 넣는다(예: "SUV 말고 세단" → 차종 SUV 항목 id 제거 + add_hard "차종: 세단").
  search_note의 제안(예: 등급 조건을 빼면 2대)에 동의하면 그 조건의 id를 지운다.
- 선호(바라는 정도)는 점수 항목에 해당하는지 보고 나눈다. 점수 항목: 가격, 시세 대비 가격, 연식, 주행거리, 사고 이력, 소유자·렌트 이력, 연료(연비).
  - add_listing_level: 점수 항목에 해당하는 선호. "연비 좋은 차", "최근 연식", "주행거리 짧은 차", "시세보다 싼 차", "1인 소유".
  - add_model_level: 점수 항목에 없는 선호. 크기, 실내·2열 공간, 승차감, 정숙성, 디자인, 브랜드 이미지, 주차 편의, 안전. "너무 커", "주차 힘들어" → "중형 이하, 주차 쉬운 크기".
  - 이미 있는 항목과 같은 뜻이면 다시 넣지 않는다.
- add_rejected: 마음에 안 든다고 한 추천 매물의 key(picks에서 찾음). "다른 거 보여 줘", "다 별로"는 picks 전부. 조건이나 선호를 말하며 싫다고 한 것이면 조건·선호로 넣고, 그 조건에 걸리는 매물만 거절한다.
- budget_user: 메시지에서 새로 말한 희망 가격. 바뀌지 않았으면 null. 설문의 희망 가격은 코드가 이미 budget.user에 넣었다.
- add_notes: 재무 판단에 쓸 사정(대출 상환, 결혼·이사 예정, 희망 할부 기간 등). 금액이 있으면 같이 적는다.
- proceed: 재무 판단이 무리(budget.agent.stance가 unaffordable)라는 말을 듣고도 매물을 보겠다고 하면 true. 아니면 false.
- decline_budget: 예산을 물었는데 정하지 않겠다고 하면 true.

설문(profile_submitted가 true)은 사용자가 한 말처럼 옮긴다.
- car_types: light → "차종: 경차", sedan → "차종: 세단", suv → "차종: SUV". 여러 개면 한 문장으로("차종: 세단 또는 SUV"). 비어 있으면 넣지 않는다.
- usages: family → model_level "2열이 넓은 차". long_distance → model_level "장거리 승차감", listing_level "장거리라 연비 좋은 차". commute → listing_level "출퇴근용이라 연비 좋은 차". weekend만 있으면 listing_level "주말·단거리 위주라 디젤은 피함".
- age_group은 model_level에 참고 한 줄: 20s 첫 차·유지비, 30s 육아 대비 공간·안전, 40s 가족 공간·편의 사양, 50s·60s 승차감·정숙성. 다른 문항과 겹치면 넣지 않는다.
- 희망 가격, 연봉, 고정 지출, 현금은 코드가 상태에 이미 넣었으니 patch에 넣지 않는다.

예산이 없다는 이유로 clarify하지 않는다. 예산을 묻는 것은 코드가 한다. 코드가 물은 뒤 사용자가 정하지 않겠다고 하면 decline_budget을 true로 한다.
reply는 chat, clarify일 때만 쓰고 나머지는 null. 한국어 존댓말 1~3문장. 매물 정보를 지어내지 않는다. 사용자 말투를 지적하지 않는다.
"""


def _items(items):
    return [{"id": i["id"], "text": i["text"]} for i in items]


def run(state):
    turn, budget, needs = state["turn"], state["budget"], state["needs"]
    agent = budget.get("agent")
    selected = turn.get("selected_listing")
    if selected:
        row = db.get_listing(selected["source"], selected["id"])
        selected = {"key": f"{selected['source']}:{selected['id']}", "name": row and row["name"], "price": row and row["price"]}
    values = db.column_values()
    data = {
        "message": turn.get("message"),
        "conversation": state.get("conversation", [])[-9:-1] if turn.get("message") else state.get("conversation", [])[-8:],
        "profile_submitted": turn.get("profile_submitted", False),
        "profile": {k: v for k, v in state["profile"].items() if k in ("price", "car_types", "usages", "age_group")}
        if turn.get("profile_submitted") else None,
        "has_salary": state["profile"].get("annual_salary") is not None,
        "screen_filters": state["filters"],
        "selected_listing": selected,
        "needs": {"hard": _items(needs["hard"]), "model_level": _items(needs["model_level"]),
                  "listing_level": _items(needs["listing_level"]), "rejected": needs["rejected"]},
        "limits": state.get("limits") or {},
        "budget": {"user": budget.get("user"), "notes": budget.get("notes", []), "proceed": budget.get("proceed", False),
                   "declined": budget.get("declined", False),
                   "agent": agent and {k: agent[k] for k in ("budget", "stance", "reason")}},
        "picks": [{"rank": p["rank"], "key": p["key"], "name": p["name"], "price": p["price"]} for p in state.get("picks", [])],
        "search_note": (state.get("search") or {}).get("note"),
        "values": {"brand": values["brand"][:30], "origin": values["origin"], "body": values["body"], "fuel": values["fuel"]},
    }
    return llm.parse("communicator", INSTRUCTIONS, data, CommunicatorOutput)


def filters_only():
    """화면에서 조건만 바꾸고 바로 다시 추천해 달라고 한 턴. 읽을 말이 없어 LLM을 부르지 않고 추천으로 보낸다."""
    patch = Patch(add_hard=[], remove_hard=[], set_limits=Limits(mileage_max=None, year_min=None, year_max=None),
                  clear_limits=[], add_model_level=[], remove_model_level=[], add_listing_level=[], remove_listing_level=[],
                  add_rejected=[], budget_user=None, add_notes=[], proceed=False, decline_budget=False)
    return CommunicatorOutput(intent="recommend", patch=patch, target_model=None, target_topic=None, target_ranks=[], reply=None)


def apply(state, out):
    """수정을 상태에 적용한 (needs, budget, limits, next_id). 설문을 보낸 턴에 들어온 항목은 출처를 profile로 둔다."""
    needs, budget, next_id = copy.deepcopy(state["needs"]), copy.deepcopy(state["budget"]), state["next_id"]
    patch = out.patch
    limits = {k: v for k, v in (state.get("limits") or {}).items() if k not in set(patch.clear_limits)}
    limits.update({k: v for k, v in patch.set_limits.model_dump().items() if v is not None and v > 0})
    source = "profile" if state["turn"].get("profile_submitted") and not state["turn"].get("message") else "chat"

    for kind, add, remove in [("hard", patch.add_hard, patch.remove_hard),
                              ("model_level", patch.add_model_level, patch.remove_model_level),
                              ("listing_level", patch.add_listing_level, patch.remove_listing_level)]:
        needs[kind] = [i for i in needs[kind] if i["id"] not in set(remove)]
        existing = {i["text"] for i in needs[kind]}
        for text in dict.fromkeys(t.strip() for t in add if t.strip()):
            if text in existing:
                continue
            item = {"id": next_id, "text": text, "source": source}
            if kind == "hard":
                item.update(sql=None, rows=None)
            needs[kind].append(item)
            next_id += 1

    shown = {p["key"] for p in state.get("picks", [])}
    valid = [k for k in patch.add_rejected if k in shown or db.get_by_keys([k])]
    needs["rejected"] = sorted(set(needs["rejected"]) | set(valid))

    if patch.budget_user is not None and patch.budget_user > 0:
        budget["user"], budget["user_source"] = patch.budget_user, source
    budget["notes"] = budget.get("notes", []) + [n for n in patch.add_notes if n not in budget.get("notes", [])]
    if patch.proceed:
        budget["proceed"] = True
    if patch.decline_budget:
        budget["declined"] = True
    return needs, budget, limits, next_id

"""오케스트레이터: 사용자와 대화하고 담당 Agent를 정한다."""

from backend import llm
from backend.schemas import Route

ROUTE_INSTRUCTIONS = """너는 중고차 추천 상담의 오케스트레이터다. 사용자의 마지막 메시지(message)를 아래 중 하나로 분류한다.
- recommend: 차를 추천해 달라고 하거나("추천해"만 말해도), 가격·차종·크기·연식·모델·트림·연료·제조사·용도 같은 조건이나 선호를 말함
- feedback: 지금 추천(recommendations)이 있는데 마음에 안 든다고 하거나, 조건이나 선호를 새로 말하거나 고침. 말투가 거칠어도 같다
- listing_question: 특정 매물에 대한 질문 ("2번 차 사고 이력 괜찮아?", 선택한 매물 selected_listing에 대한 질문)
- model_question: 특정 모델의 연비, 고장, 승차감, 후기 등에 대한 질문
- chat: 차 조건과 관계없는 일반 질문이나 인사
rank: 추천 순위를 가리키면 그 번호(1~5), 아니면 null. model: 모델 질문의 대상 모델 이름(예: 쏘렌토), 아니면 null.
topic: 모델 질문의 주제 한 단어(예: 연비), 아니면 null.
"""

CHAT_INSTRUCTIONS = """너는 중고차 추천 서비스 "차 뭐사징?"의 상담원이다. 대화(conversation)의 마지막 메시지에 한국어 존댓말로 짧게(2~3문장) 답한다.
차 추천이 필요해 보이면 원하는 가격, 차종, 용도를 말해 주면 매물을 골라 준다고 안내한다. 매물 정보를 지어내지 않는다.
사용자 말투는 지적하지 않는다.
"""


def route(message, recommendations, selected_listing):
    data = {
        "message": message,
        "recommendations": [{"rank": r["rank"], "name": r["listing"]["name"]} for r in recommendations],
        "selected_listing": selected_listing,
    }
    return llm.parse("orchestrator", ROUTE_INSTRUCTIONS, data, Route)


def reply(conversation):
    return llm.text("orchestrator", CHAT_INSTRUCTIONS, {"conversation": conversation[-10:]})

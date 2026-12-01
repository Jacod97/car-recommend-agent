"""리뷰 에이전트: 모델에 대한 질문에 리뷰 문단을 근거로 답한다. 검색은 리뷰 검색 도구(코드)가 하고, 에이전트는 근거로 답을 쓴다."""

from backend import db, llm
from backend.schemas import Answer
from backend.tools import review_search

INSTRUCTIONS = """너는 자동차 커뮤니티 글을 근거로 답하는 리뷰 에이전트다. posts(리뷰 문단)만 근거로 사용자의 질문(question)에 답한다.
- 글에 없는 내용은 지어내지 않는다. 의견이 갈리면 갈린다고 말한다. 질문과 관계없는 문단은 무시한다.
- 근거가 질문에 답하기에 부족하면 부족하다고 말한다.
- 한국어 존댓말 3~5문장. 마지막에 "커뮤니티 의견이라 개인차가 있어요"처럼 한계를 짧게 덧붙인다.
"""


def answer(model, topic, question):
    """(답변, 인용 목록). 모델을 모르거나 글이 없으면 LLM을 부르지 않고 그렇다고 답한다."""
    name = db.resolve_model(model) if model else None
    if not name:
        return ("어떤 모델이 궁금하신지 알려 주세요." if not model else f"수집한 커뮤니티 글에서 {model} 이야기를 찾지 못했어요."), []
    # 모델로 이미 걸렀으니 의미 검색은 주제로 한다. 모델 이름이 들어가면 그 모델의 아무 글에나 끌린다
    topics = list(dict.fromkeys(review_search.keywords(f"{topic or ''} {question}") + ([topic] if topic else [])))
    found = review_search.search(topic or question, [name], k=8, topics=topics)
    if not found:
        return f"수집한 커뮤니티 글에서 {name} 이야기를 찾지 못했어요.", []
    data = {"model": name, "question": question,
            "posts": [{"kind": f["kind"], "title": f["title"], "text": f["text"]} for f in found]}
    return llm.parse("review", INSTRUCTIONS, data, Answer).text, review_search.citations(found)

"""리뷰: 모델에 대한 리뷰·커뮤니티 근거를 찾아 요약한다. 지금은 보배드림 글에서 모델 이름으로 찾는다 (벡터 인덱스는 나중에)."""

import json
from functools import cache

from backend import llm
from backend.config import REVIEW_PATH

INSTRUCTIONS = """너는 자동차 커뮤니티 글을 요약하는 리뷰 에이전트다. posts(보배드림 글과 댓글)만 근거로 사용자의 질문(question)에 답한다.
- 글에 없는 내용은 지어내지 않는다. 의견이 갈리면 갈린다고 말한다.
- 한국어 존댓말로 3~5문장. 마지막에 "커뮤니티 의견이라 개인차가 있어요"처럼 한계를 짧게 덧붙인다.
"""


@cache
def posts():
    return [json.loads(line) for line in open(REVIEW_PATH, encoding="utf-8")]


def answer(model, topic, question):
    """(답변, 인용 목록). model이 없거나 글이 없으면 찾지 못했다고 답한다."""
    if not model:
        return "어떤 모델이 궁금하신지 알려 주세요.", []
    key = model.replace(" ", "")
    hits = [p for p in posts() if key in (p["title"] + (p.get("body") or "")).replace(" ", "")]
    if topic:
        hits = [p for p in hits if topic in p["title"] + (p.get("body") or "")] or hits
    hits = sorted(hits, key=lambda p: len(p.get("comments") or []), reverse=True)[:5]
    if not hits:
        return f"수집한 커뮤니티 글에서 {model} 이야기를 찾지 못했어요.", []
    data = {
        "question": question,
        "posts": [{"title": p["title"], "body": (p.get("body") or "")[:600],
                   "comments": [(c.get("text") or "")[:200] for c in (p.get("comments") or [])[:8]]} for p in hits],
    }
    citations = [{"title": p["title"], "source": "보배드림", "url": p["url"]} for p in hits]
    return llm.text("review", INSTRUCTIONS, data), citations

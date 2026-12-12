"""리뷰 검색: 질의 문장과 모델로 리뷰 문단을 찾는다. LLM 없이 찾는다.

임베딩(data/review_vectors.npy)이 있으면 의미 점수에 주제어 점수를 더하고, 없으면 주제어와 낱말로만 찾는다.
주제어("연비", "승차감")를 더하는 이유: 짧은 한국어 댓글은 의미 점수만 보면 질문 속 모델 이름이 비슷한 글(같은 모델의 타이어 글 등)에 끌린다.
모델을 주면 그 모델 태그가 붙은 문단 안에서만 찾는다.
"""

import re
from collections import Counter
from functools import cache, lru_cache

import numpy as np

from backend import db, usage
from backend.config import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL, REVIEW_DB_PATH, REVIEW_VECTORS_PATH

# 차를 고를 때 자주 묻는 주제어. 질의에 있으면 그 낱말이 든 문단에 점수를 더한다
TOPICS = ["연비", "승차감", "2열", "3열", "실내", "공간", "트렁크", "소음", "정숙", "고장", "결함", "누유", "유지비", "보험", "세금",
          "주차", "디자인", "가성비", "안전", "옵션", "가속", "출력", "힘", "하이브리드", "디젤", "가솔린", "전기", "충전", "LPG",
          "시트", "핸들링", "브레이크", "미션", "변속", "내구성", "감가", "중고가", "패밀리카", "장거리", "출퇴근", "캠핑", "차박"]
TOPIC_WEIGHT = 0.2  # 의미 점수(코사인, 보통 0.2~0.6)에 더하는 주제어 점수의 최댓값


def keywords(text):
    return [w for w in TOPICS if w.lower() in (text or "").lower()]


@cache
def _index():
    if not REVIEW_DB_PATH.exists():
        return [], None, {}
    rows = db.select("SELECT * FROM chunks ORDER BY id", path=REVIEW_DB_PATH)
    vectors = np.load(REVIEW_VECTORS_PATH).astype(np.float32) if REVIEW_VECTORS_PATH.exists() else None
    if vectors is not None and len(vectors) != len(rows):
        vectors = None  # 표와 벡터가 다른 때 만들어졌으면 낱말 검색으로 찾는다
    by_model = {}
    for row in rows:
        row["model_list"] = row["models"].strip("|").split("|")
        for model in row["model_list"]:
            by_model.setdefault(model, []).append(row["id"])
    return rows, vectors, {m: np.asarray(ids) for m, ids in by_model.items()}


@lru_cache(maxsize=256)
def _embed(query):
    from openai import OpenAI
    response = OpenAI().embeddings.create(model=EMBEDDING_MODEL, input=[query], dimensions=EMBEDDING_DIMENSIONS)
    usage.record("review_search", EMBEDDING_MODEL, response.usage.prompt_tokens)
    vector = np.asarray(response.data[0].embedding, dtype=np.float32)
    return vector / np.linalg.norm(vector)


def _candidates(models):
    rows, _, by_model = _index()
    if not models:
        return np.arange(len(rows))
    names = {db.resolve_model(m) or m for m in models}
    ids = [by_model[m] for m in names if m in by_model]
    return np.unique(np.concatenate(ids)) if ids else np.asarray([], dtype=int)


def _scores(query, ids, topics):
    rows, vectors, _ = _index()
    topic = np.asarray([sum(t.lower() in rows[i]["text"].lower() for t in topics) / len(topics) for i in ids]) if topics else 0
    if vectors is not None and query:
        return vectors[ids] @ _embed(query) + TOPIC_WEIGHT * topic
    words = set(re.findall(r"[가-힣A-Za-z0-9]{2,}", query or ""))
    return topic + np.asarray([0.1 * sum(w in rows[i]["text"] for w in words) for i in ids], dtype=float)


def search(query, models=None, k=6, per_post=2, topics=None):
    """질의와 모델 → 리뷰 문단 k개. 한 글에서 per_post개까지만 가져와 여러 글의 의견을 본다.
    topics를 주지 않으면 질의에 든 주제어(TOPICS)를 쓴다."""
    rows, _, _ = _index()
    ids = _candidates(models)
    if not len(ids):
        return []
    topics = list(dict.fromkeys(t for t in (topics or keywords(query)) if t))
    order = ids[np.argsort(-_scores(query, ids, topics))]
    picked, per = [], Counter()
    for i in order:
        row = rows[int(i)]
        if per[row["post_id"]] >= per_post:
            continue
        per[row["post_id"]] += 1
        picked.append({"models": row["model_list"], "kind": "글" if row["kind"] == "post" else "댓글", "title": row["title"],
                       "text": row["text"][:300], "source": row["source"], "url": row["url"]})
        if len(picked) == k:
            break
    return picked


def model_counts(query, models=None, k=40):
    """질의에 가까운 문단 k개에 붙은 모델 태그 수. 니즈 문장으로 후보 모델을 찾을 때 쓴다."""
    rows, _, _ = _index()
    ids = _candidates(models)
    if not len(ids):
        return {}
    top = ids[np.argsort(-_scores(query, ids, keywords(query)))][:k]
    allowed = {db.resolve_model(m) or m for m in models} if models else None
    counts = Counter(m for i in top for m in rows[int(i)]["model_list"] if allowed is None or m in allowed)
    return dict(counts.most_common())


def citations(found):
    """찾은 문단 → 인용 목록 (글마다 한 번)."""
    seen, result = set(), []
    for item in found:
        if item["url"] not in seen:
            seen.add(item["url"])
            result.append({"title": item["title"], "source": item["source"], "url": item["url"]})
    return result

"""리뷰 벡터 인덱스: 리뷰·커뮤니티 글을 문단으로 쪼개 모델 태그를 붙이고 임베딩한다.

- 문단: 글은 제목 + 본문 문단(400자 안팎으로 묶음), 댓글은 20자 이상만.
- 태그: 모델 사전(models 표)의 별칭으로 찾는다. 문단에 모델이 없으면 글 제목의 모델을 물려받는다(제목 모델이 3개 이하일 때).
- 모델 태그가 없는 문단은 모델 이야기가 아니라서 넣지 않는다. 광고 글도 뺀다.
- 결과: data/reviews.db(chunks 표, backend.db.REVIEW_SCHEMA) + data/review_vectors.npy(같은 순서, float16, 정규화).

실행: uv run python scripts/preprocess/review_index.py --dry-run   (태그와 예상 비용만, 토큰을 쓰지 않음)
      uv run python scripts/preprocess/review_index.py             (임베딩까지)
먼저 build.py로 models 표를 만들어 둔다.
"""

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

import numpy as np

from backend import db, usage
from backend.config import (EMBEDDING_DIMENSIONS, EMBEDDING_MODEL, KRW_PER_USD, REVIEW_DB_PATH, REVIEW_SOURCES,
                            REVIEW_VECTORS_PATH)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import car_models  # noqa: E402

AD = re.compile(r"해드렸습니다|해드립니다|\[정보\]|문의\s*주세요|카톡\s*상담")
URL = re.compile(r"https?://\S+")
CHUNK_CHARS = 400
EMBED_CHARS = 600
BATCH = 256


def paragraphs(body):
    """본문을 줄 단위로 나눠 CHUNK_CHARS 안팎으로 묶는다."""
    lines = [line.strip() for line in URL.sub("", body or "").splitlines() if line.strip()]
    chunks, current = [], ""
    for line in lines:
        if current and len(current) + len(line) > CHUNK_CHARS:
            chunks.append(current)
            current = ""
        current = f"{current} {line}".strip()
    if current:
        chunks.append(current)
    return [c for c in chunks if len(c) >= 20]


def tag(text, patterns):
    return [name for name, pattern in patterns.items() if pattern.search(text)]


def build_chunks(patterns):
    chunks, seen = [], set()
    for path in REVIEW_SOURCES:
        for line in open(path, encoding="utf-8"):
            post = json.loads(line)
            title, body = post["title"] or "", post.get("body") or ""
            if AD.search(title + body):
                continue
            title_models = tag(title, patterns)
            inherit = title_models if len(title_models) <= 3 else []
            parts = [("post", title + " " + p) for p in paragraphs(body)] or [("post", title)]
            parts += [("comment", URL.sub("", c.get("text") or "").strip()) for c in post.get("comments") or []]
            for kind, text in parts:
                if len(text) < 20 or text in seen:
                    continue
                models = tag(text, patterns) or inherit
                if not models:
                    continue
                seen.add(text)
                chunks.append({"post_id": post["id"], "source": "보배드림", "title": title, "url": post["url"], "kind": kind,
                               "text": text, "models": "|" + "|".join(models) + "|", "recommends": post.get("recommends"),
                               "posted_at": post.get("posted_at")})
    return chunks


def embed(texts):
    from openai import OpenAI
    client = OpenAI()
    vectors = []
    for start in range(0, len(texts), BATCH):
        batch = [t[:EMBED_CHARS] for t in texts[start:start + BATCH]]
        response = client.embeddings.create(model=EMBEDDING_MODEL, input=batch, dimensions=EMBEDDING_DIMENSIONS)
        usage.record("review_index", EMBEDDING_MODEL, response.usage.prompt_tokens)
        vectors += [d.embedding for d in response.data]
        print(f"  임베딩 {min(start + BATCH, len(texts))}/{len(texts)}", flush=True)
    matrix = np.asarray(vectors, dtype=np.float32)
    matrix /= np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix.astype(np.float16)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="태그와 예상 비용만 보고 임베딩하지 않는다")
    args = parser.parse_args()

    patterns = car_models.patterns({name: info["aliases"] for name, info in db.models().items()})
    chunks = build_chunks(patterns)
    texts = [f"{c['title']}\n{c['text']}" if c["kind"] == "comment" else c["text"] for c in chunks]
    chars = sum(min(len(t), EMBED_CHARS) for t in texts)
    per_model = {}
    for c in chunks:
        for m in c["models"].strip("|").split("|"):
            per_model[m] = per_model.get(m, 0) + 1
    top = sorted(per_model.items(), key=lambda kv: -kv[1])
    # 한글은 대략 1글자에 1토큰 안팎이라 글자 수를 토큰 수 상한으로 본다
    estimate = usage.cost(EMBEDDING_MODEL, chars)
    print(f"문단 {len(chunks):,}개 (글 {sum(c['kind'] == 'post' for c in chunks):,}, 댓글 {sum(c['kind'] == 'comment' for c in chunks):,}), "
          f"모델 {len(per_model)}개, 임베딩 글자 수 {chars:,} → 예상 비용 최대 ${estimate:.3f} (약 {estimate * KRW_PER_USD:,.0f}원)")
    print("문단 많은 모델:", top[:15])
    if args.dry_run:
        return

    vectors = embed(texts)
    REVIEW_DB_PATH.unlink(missing_ok=True)
    con = sqlite3.connect(REVIEW_DB_PATH)
    con.execute(db.REVIEW_SCHEMA)
    con.executemany("INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [(i, c["post_id"], c["source"], c["title"], c["url"], c["kind"], c["text"], c["models"], c["recommends"],
                      c["posted_at"]) for i, c in enumerate(chunks)])
    con.commit()
    np.save(REVIEW_VECTORS_PATH, vectors)
    print(REVIEW_DB_PATH, len(chunks), "문단,", REVIEW_VECTORS_PATH, vectors.shape)
    print(usage.report("") if not usage.TAG else usage.report(usage.TAG))


if __name__ == "__main__":
    main()

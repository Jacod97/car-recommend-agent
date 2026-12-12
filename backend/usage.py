"""LLM·임베딩 호출마다 토큰 수와 비용을 logs/usage.jsonl에 남기고, 합계를 원화로 낸다.

합계 보기: uv run python -m backend.usage            (전체)
           uv run python -m backend.usage <태그>     (그 태그로 남긴 호출만. 태그는 USAGE_TAG 환경변수나 usage.TAG)
"""

import json
import os
import sys
import threading
from collections import defaultdict
from datetime import datetime

from backend.config import KRW_PER_USD, PRICES, USAGE_LOG

TAG = os.getenv("USAGE_TAG", "")
_lock = threading.Lock()


def price_of(model):
    """모델 이름(날짜가 붙은 이름 포함) → (입력, 캐시된 입력, 출력) 달러/100만 토큰."""
    for name in sorted(PRICES, key=len, reverse=True):
        if model == name or model.startswith(name + "-"):
            return PRICES[name]
    return None


def cost(model, input_tokens, cached=0, output_tokens=0):
    price = price_of(model)
    if price is None:
        return None
    p_in, p_cached, p_out = price
    return ((input_tokens - cached) * p_in + cached * p_cached + output_tokens * p_out) / 1_000_000


def record(agent, model, input_tokens, cached=0, output_tokens=0, reasoning=0):
    usd = cost(model, input_tokens, cached, output_tokens)
    entry = {"at": datetime.now().isoformat(timespec="seconds"), "tag": TAG, "agent": agent, "model": model,
             "input": input_tokens, "cached": cached, "output": output_tokens, "reasoning": reasoning,
             "usd": usd, "krw": None if usd is None else round(usd * KRW_PER_USD, 3)}
    with _lock:
        USAGE_LOG.parent.mkdir(exist_ok=True)
        with open(USAGE_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def from_response(agent, response):
    """Responses API 응답의 usage를 남긴다."""
    u = response.usage
    if u is None:
        return None
    cached = getattr(u.input_tokens_details, "cached_tokens", 0) or 0
    reasoning = getattr(u.output_tokens_details, "reasoning_tokens", 0) or 0
    return record(agent, response.model, u.input_tokens, cached, u.output_tokens, reasoning)


def entries(tag=None):
    if not USAGE_LOG.exists():
        return []
    rows = [json.loads(line) for line in open(USAGE_LOG, encoding="utf-8") if line.strip()]
    return [r for r in rows if tag is None or r.get("tag") == tag]


def summary(tag=None):
    rows = entries(tag)
    by = defaultdict(lambda: {"calls": 0, "input": 0, "cached": 0, "output": 0, "reasoning": 0, "usd": 0.0})
    for r in rows:
        for group in (f"{r['agent']} ({r['model']})", "합계"):
            b = by[group]
            b["calls"] += 1
            for k in ("input", "cached", "output", "reasoning"):
                b[k] += r[k] or 0
            b["usd"] += r["usd"] or 0
    for b in by.values():
        b["krw"] = round(b["usd"] * KRW_PER_USD, 1)
    return dict(by)


def report(tag=None):
    rows = summary(tag)
    lines = [f"{'구분':<42} {'호출':>4} {'입력':>10} {'캐시':>9} {'출력':>8} {'추론':>8} {'달러':>8} {'원':>7}"]
    for name, b in sorted(rows.items(), key=lambda kv: (kv[0] == "합계", kv[0])):
        lines.append(f"{name:<42} {b['calls']:>4} {b['input']:>10,} {b['cached']:>9,} {b['output']:>8,} {b['reasoning']:>8,}"
                     f" {b['usd']:>8.4f} {b['krw']:>7,.1f}")
    lines.append(f"환율 {KRW_PER_USD:,.0f}원/달러로 환산")
    return "\n".join(lines)


if __name__ == "__main__":
    print(report(sys.argv[1] if len(sys.argv) > 1 else None))

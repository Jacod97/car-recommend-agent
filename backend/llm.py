"""LLM 호출. OpenAI Responses API를 쓰고, 구조화 출력은 pydantic 모델로 받는다."""

import json
import time
from functools import cache

from openai import OpenAI

from backend import trace
from backend.config import AGENT_MODELS, REASONING_EFFORT


@cache
def client():
    return OpenAI()  # OPENAI_API_KEY는 .env에서 읽는다 (config.py)


def _options(agent):
    options = {"model": AGENT_MODELS[agent]}
    if REASONING_EFFORT:
        options["reasoning"] = {"effort": REASONING_EFFORT}
    return options


def _content(data):
    return data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, default=str)


def parse(agent, instructions, data, schema):
    """구조화 출력: schema(pydantic 모델) 객체를 돌려준다."""
    trace.log(f"{agent} 입력", data)
    start = time.time()
    response = client().responses.parse(
        **_options(agent), instructions=instructions, input=_content(data), text_format=schema
    )
    trace.log(f"{agent} 출력 ({AGENT_MODELS[agent]}, {time.time() - start:.1f}초)", response.output_parsed.model_dump())
    return response.output_parsed


def text(agent, instructions, data):
    trace.log(f"{agent} 입력", data)
    start = time.time()
    response = client().responses.create(**_options(agent), instructions=instructions, input=_content(data))
    trace.log(f"{agent} 출력 ({AGENT_MODELS[agent]}, {time.time() - start:.1f}초)", response.output_text)
    return response.output_text

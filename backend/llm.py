"""LLM 호출. OpenAI Responses API를 쓰고, 구조화 출력은 pydantic 모델로 받는다."""

import json
from functools import cache

from openai import OpenAI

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
    response = client().responses.parse(
        **_options(agent), instructions=instructions, input=_content(data), text_format=schema
    )
    return response.output_parsed


def text(agent, instructions, data):
    response = client().responses.create(**_options(agent), instructions=instructions, input=_content(data))
    return response.output_text

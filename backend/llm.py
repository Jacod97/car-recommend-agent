"""LLM 호출. OpenAI Responses API를 쓰고, 구조화 출력은 pydantic 모델로 받는다.

호출마다 토큰 수와 비용을 usage.py로 남긴다. 응답이 비거나 거절되면 LLMError를 내서 API가 503으로 답하게 한다.
"""

import json
import time
from functools import cache

import openai
from openai import OpenAI

from backend import trace, usage
from backend.config import AGENT_MODELS, LLM_TIMEOUT, REASONING_EFFORT


class LLMError(Exception):
    """LLM이 쓸 수 있는 답을 내지 못함 (거절, 잘림, 도구 호출이 끝나지 않음)."""


@cache
def client():
    return OpenAI(timeout=LLM_TIMEOUT, max_retries=1)  # OPENAI_API_KEY는 .env에서 읽는다 (config.py)


def _options(agent):
    options = {"model": AGENT_MODELS[agent]}
    if REASONING_EFFORT:
        options["reasoning"] = {"effort": REASONING_EFFORT}
    return options


def _content(data):
    return data if isinstance(data, str) else json.dumps(data, ensure_ascii=False, default=str)


def _log(agent, label, start, response, value):
    entry = usage.from_response(agent, response) or {}
    cost = f", {entry['krw']:.2f}원" if entry.get("krw") is not None else ""
    trace.log(f"{agent} {label} ({response.model}, {time.time() - start:.1f}초, 입력 {entry.get('input', 0):,} "
              f"출력 {entry.get('output', 0):,}토큰{cost})", value)


def tool(name, args_model, description, func):
    """도구 정의: 이름, 인자 형식(pydantic), 설명, 실행할 함수."""
    return {"name": name, "args": args_model, "func": func,
            "param": openai.pydantic_responses_function_tool(args_model, name=name, description=description)}


def parse(agent, instructions, data, schema, tools=(), max_rounds=3):
    """구조화 출력: schema 객체를 돌려준다. tools가 있으면 도구를 부를 수 있고, 마지막 차례에는 도구 없이 답하게 한다."""
    trace.log(f"{agent} 입력", data)
    by_name = {t["name"]: t for t in tools}
    request = {**_options(agent), "instructions": instructions, "input": _content(data), "text_format": schema}
    for round_ in range(max_rounds + 1):
        if tools:
            request["tools"] = [t["param"] for t in tools]
            request["tool_choice"] = "none" if round_ == max_rounds else "auto"
        start = time.time()
        try:
            response = client().responses.parse(**request)
        except openai.LengthFinishReasonError as error:
            raise LLMError(f"{agent}: 응답이 잘렸습니다") from error
        calls = [item for item in response.output if item.type == "function_call"]
        if not calls:
            parsed = response.output_parsed
            _log(agent, "출력", start, response, parsed.model_dump() if parsed else response.output_text)
            if parsed is None:
                raise LLMError(f"{agent}: 구조화 출력이 없습니다 (status={response.status})")
            return parsed
        outputs = []
        for call in calls:
            spec = by_name.get(call.name)
            try:
                args = spec["args"].model_validate_json(call.arguments)
                result = spec["func"](**args.model_dump())
            except Exception as error:  # 도구 오류는 에이전트에게 알려 고치게 한다
                result = {"error": f"{type(error).__name__}: {error}"}
            outputs.append({"type": "function_call_output", "call_id": call.call_id,
                            "output": json.dumps(result, ensure_ascii=False, default=str)})
        _log(agent, f"도구 호출 {round_ + 1}", start, response,
             {"calls": [{"name": c.name, "arguments": c.arguments} for c in calls],
              "results": [o["output"][:2000] for o in outputs]})
        request["input"] = outputs
        request["previous_response_id"] = response.id
    raise LLMError(f"{agent}: 도구 호출이 끝나지 않았습니다")

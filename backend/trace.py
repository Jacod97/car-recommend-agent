"""에이전트 사이에 오가는 데이터를 남긴다. 어느 단계가 잘못했는지 보려고 쓴다.

콘솔에는 긴 목록을 줄여서 찍고, logs/trace.log에는 전부 남긴다. TRACE=0이면 끈다.
"""

import json
import os
import sys
import threading
from datetime import datetime

from backend.config import ROOT

ENABLED = os.getenv("TRACE", "1") != "0"
LOG_PATH = ROOT / "logs" / "trace.log"
CONSOLE_LIST_MAX = 15  # 콘솔에서 목록은 앞 15개만

_lock = threading.Lock()
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")  # 콘솔 인코딩에 없는 글자가 있어도 멈추지 않게


def _json(value):
    return json.dumps(value, ensure_ascii=False, default=str)


def _render(data, limit=None):
    """dict는 키마다 한 줄, dict 목록은 항목마다 한 줄."""
    if not isinstance(data, dict):
        return data if isinstance(data, str) else _json(data)
    lines = []
    for key, value in data.items():
        if isinstance(value, list) and value and all(isinstance(v, dict) for v in value):
            shown = value[:limit] if limit else value
            lines.append(f"  {key}: ({len(value)}개)")
            lines += [f"    {_json(v)}" for v in shown]
            if len(shown) < len(value):
                lines.append(f"    ... 외 {len(value) - len(shown)}개 (전체는 logs/trace.log)")
        else:
            lines.append(f"  {key}: {value if isinstance(value, str) else _json(value)}")
    return "\n".join(lines)


def log(step, data=None):
    if not ENABLED:
        return
    head = f"\n===== {datetime.now():%H:%M:%S} {step} ====="
    with _lock:
        print(head + ("\n" + _render(data, CONSOLE_LIST_MAX) if data is not None else ""), flush=True)
        LOG_PATH.parent.mkdir(exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(head + ("\n" + _render(data) if data is not None else "") + "\n")

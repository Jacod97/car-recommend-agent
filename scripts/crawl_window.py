import argparse
import ctypes
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from datetime import date
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent

# 엔카는 docs/crawler.md에 적힌 대로 수집하지 않아 넣지 않는다
JOBS = {
    "hyundai": ["crawl.py", "hyundai"],
    "kia": ["crawl.py", "kia"],
    "heydealer": ["crawl.py", "heydealer"],
    "kcar": ["crawl_kcar.py"],
    "bobaedream": ["crawl_bobaedream.py"],
    "fueleff": ["crawl_fueleff.py"],
}

ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
REFRESH_SEC = 0.2
STOP_WAIT_SEC = 2
TAIL_LINES = 8


class Job:
    def __init__(self, name: str, cmd: list[str], log_path: Path):
        self.name = name
        self.log_path = log_path
        self.msg = "시작"
        self.start = time.monotonic()
        self.end: float | None = None
        self.proc = subprocess.Popen(
            cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace",
            env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"},
        )
        threading.Thread(target=self.read, daemon=True).start()

    def read(self) -> None:
        with self.log_path.open("w", encoding="utf-8") as log:
            for line in self.proc.stdout:
                log.write(line)
                log.flush()
                msg = "".join(ch for ch in ANSI.sub("", line) if ch.isprintable()).strip()
                if msg:
                    self.msg = msg.removeprefix(f"[{self.name}] ")
        self.proc.wait()
        self.end = time.monotonic()

    def status(self) -> str:
        sec = int((self.end or time.monotonic()) - self.start)
        state = "진행" if self.end is None else "완료" if self.proc.returncode == 0 else "실패"
        return f"{self.name:<10} {state} {sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}  {self.msg}"


def enable_ansi() -> bool:
    if not sys.stdout.isatty():
        return False
    if os.name != "nt":
        return True
    kernel32 = ctypes.windll.kernel32
    kernel32.GetStdHandle.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(kernel32.GetStdHandle(-11))
    mode = ctypes.c_uint32()
    if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
        return False
    return bool(kernel32.SetConsoleMode(handle, mode.value | ENABLE_VIRTUAL_TERMINAL_PROCESSING))


def fit(text: str, width: int) -> str:
    used = 0
    for i, ch in enumerate(text):
        used += 2 if unicodedata.east_asian_width(ch) in "WFA" else 1
        if used > width:
            return text[:i]
    return text


def draw(jobs: list[Job], first: bool) -> None:
    width = shutil.get_terminal_size().columns - 1
    lines = "".join(f"\r\x1b[2K{fit(job.status(), width)}\n" for job in jobs)
    sys.stdout.write(("" if first else f"\x1b[{len(jobs)}A") + lines)
    sys.stdout.flush()


def main() -> None:
    parser = argparse.ArgumentParser(description="수집을 한꺼번에 병렬로 실행 (Windows용)")
    parser.add_argument("--limit", type=int, help="시험용: 앞에서부터 N건만 받는다 (표시연비는 1쪽)")
    parser.add_argument("--date", default=date.today().isoformat(), help="저장할 날짜 폴더 (이어받기용)")
    parser.add_argument("--parse-only", action="store_true", help="받지 않고 저장된 원본만 다시 정리한다")
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")

    log_dir = ROOT / "data" / "logs" / args.date
    log_dir.mkdir(parents=True, exist_ok=True)
    jobs: list[Job] = []
    for name, (script, *site) in JOBS.items():
        cmd = [sys.executable, str(SCRIPTS / script), *site, "--date", args.date]
        if name == "fueleff":
            if args.parse_only:
                continue
            if args.limit:
                cmd += ["--limit-pages", "1"]
        else:
            if args.limit:
                cmd += ["--limit", str(args.limit)]
            if args.parse_only:
                cmd.append("--parse-only")
        jobs.append(Job(name, cmd, log_dir / f"{name}.log"))

    ansi = enable_ansi()
    shown: dict[str, str] = {}
    first = True
    try:
        while True:
            done = all(job.end is not None for job in jobs)
            if ansi:
                draw(jobs, first)
                first = False
            else:
                for job in jobs:
                    msg = job.msg
                    if shown.get(job.name) != msg:
                        shown[job.name] = msg
                        print(f"[{job.name}] {msg}", flush=True)
            if done:
                break
            time.sleep(REFRESH_SEC)
    except KeyboardInterrupt:
        deadline = time.monotonic() + STOP_WAIT_SEC
        for job in jobs:
            try:
                job.proc.wait(max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                job.proc.terminate()
        raise SystemExit("중단했습니다")

    print(f"로그: {log_dir}")
    failed = [job for job in jobs if job.proc.returncode != 0]
    for job in failed:
        print(f"\n[{job.name}] 실패 (종료 코드 {job.proc.returncode})")
        print("\n".join(job.log_path.read_text(encoding="utf-8").splitlines()[-TAIL_LINES:]))
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()

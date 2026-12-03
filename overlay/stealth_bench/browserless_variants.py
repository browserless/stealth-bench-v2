# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "cryptography==50.0.0",
#   "httpx==0.28.1",
#   "openai==2.53.0",
#   "playwright==1.63.0",
#   "python-dotenv==1.2.2",
# ]
# ///
"""Diagnostic only: rerun chosen V2 tasks against Browserless connection variants.

Uses the unchanged V2 probe and judge, and swaps only the Browserless connection URL (and, for the
`explicit-solve` variant, one extra Browserless.solveCaptcha call after navigation). Results are for
understanding failures; they are never merged into a scored V2 run.
"""
from __future__ import annotations

import argparse
import asyncio
import importlib.util
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "stealth_bench"))
from run import load_tasks  # noqa: E402

BASE_PARAMS = "proxy=residential&proxyCountry=us&solveCaptchas=true&timeout=300000"
VARIANTS = {
    # Exactly the scored V2 configuration.
    "baseline": ("/stealth", BASE_PARAMS),
    # Consistent Windows / macOS identity instead of the default Linux one.
    "emulate-windows": ("/stealth", BASE_PARAMS + "&emulationOs=windows"),
    "emulate-macos": ("/stealth", BASE_PARAMS + "&emulationOs=macos"),
    "emulate-macos-apple-silicon": ("/stealth", BASE_PARAMS + "&emulationOs=macos&emulatedDevice=apple-silicon"),
    # Browser language and locale aligned with the US proxy exit.
    "locale-match": ("/stealth", BASE_PARAMS + "&proxyLocaleMatch=true"),
    "emulate-windows-locale-match": ("/stealth", BASE_PARAMS + "&emulationOs=windows&proxyLocaleMatch=true"),
    # The other stealth routes: licensed Chrome binary, and Chromium with the stealth layer.
    "chrome-stealth": ("/chrome/stealth", BASE_PARAMS),
    "chromium-stealth": ("/chromium/stealth", BASE_PARAMS),
    # Baseline plus one explicit Browserless.solveCaptcha call after navigation (diagnostic, not a setting).
    "explicit-solve": ("/stealth", BASE_PARAMS),
}
SCREEN = [v for v in VARIANTS if v not in {"baseline", "explicit-solve"}]


def load_probe():
    spec = importlib.util.spec_from_file_location("probe", ROOT / "stealth_bench/v2/probe.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


async def judge(workspace: Path) -> dict:
    env = {"PATH": os.environ["PATH"], "HOME": os.environ.get("HOME", "/root"),
           "EVAL_WORKSPACE": str(workspace), "EVAL_JUDGMENT_PATH": str(workspace / "judgment.json"),
           "EVAL_JUDGE_API_KEY": os.environ["OPENAI_API_KEY"], "EVAL_JUDGE_MODEL": "gpt-5.6-luna"}
    with (workspace / "judge.log").open("w") as log:
        process = await asyncio.create_subprocess_exec(
            sys.executable, str(ROOT / "stealth_bench/v2/judge.py"), env=env, stdout=log, stderr=log)
        await asyncio.wait_for(process.wait(), 210)
    path = workspace / "judgment.json"
    return json.loads(path.read_text()) if path.exists() else {"status": "error"}


async def attempt(probe, variant: str, task: dict, rep: int, output: Path, sem: asyncio.Semaphore) -> dict:
    path, params = VARIANTS[variant]
    async with sem:
        workspace = output / variant / f"{task['task_id']}-r{rep}"
        workspace.mkdir(parents=True)
        base = (os.environ.get("BROWSERLESS_WS_ENDPOINT") or "wss://production-sfo.browserless.io").rstrip("/")
        token = os.environ["BROWSERLESS_API_KEY"]
        solve_log: list = []

        def acquire(mode, options):
            return f"{base}{path}?token={token}&{params}", {"variant": variant, "path": path, "params": params}, None

        probe.acquire_provider = acquire
        if variant == "explicit-solve":
            from playwright.async_api import Page
            original = Page.goto

            async def goto(self, *args, **kwargs):
                try:
                    return await original(self, *args, **kwargs)
                finally:
                    async def solve():
                        await asyncio.sleep(8)
                        try:
                            cdp = await self.context.new_cdp_session(self)
                            solve_log.append(await cdp.send("Browserless.solveCaptcha", {"wait": True}))
                        except Exception as error:  # noqa: BLE001 - diagnostic record only
                            solve_log.append({"error": str(error).split("\n")[0][:300]})
                    asyncio.get_running_loop().create_task(solve())

            Page.goto = goto
        try:
            evidence = await probe.probe(task, {"browser": "browserless", "observation_seconds": 60}, workspace)
            evidence["explicit_solve"] = solve_log
            (workspace / "access.json").write_text(json.dumps(evidence, indent=2))
            verdict = await judge(workspace)
        except Exception as error:  # noqa: BLE001
            verdict = {"status": "error", "failure_class": "acquisition_error", "reason": type(error).__name__}
        finally:
            if variant == "explicit-solve":
                Page.goto = original
        category = "accessible" if verdict.get("status") == "pass" else verdict.get("failure_class", "error")
        row = {"variant": variant, "task_id": task["task_id"], "repetition": rep, "classification": category,
               "explicit_solve": [{k: v for k, v in r.items() if k != "token"} for r in solve_log if isinstance(r, dict)]}
        print(json.dumps(row), flush=True)
        return row


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--task-ids", help="Comma-separated IDs")
    parser.add_argument("--failed-from", help="Main-run dir: use every task not accessible in any pass")
    parser.add_argument("--variants", default=",".join(SCREEN))
    parser.add_argument("--repetitions", type=int, default=3)
    parser.add_argument("--concurrency", type=int, default=1)
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    index = {t["task_id"]: t for t in load_tasks()}
    if args.failed_from:
        rows = json.loads((Path(args.failed_from) / "results.json").read_text())
        ids = sorted({r["task_id"] for r in rows if r["classification"] != "accessible"})
    else:
        ids = args.task_ids.split(",")
    tasks = [index[i] for i in ids]
    print(json.dumps({"tasks": ids}), flush=True)
    output = ROOT / "run_data/stealth_v2/variants" / datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    probe = load_probe()
    rows = []
    # Variants run one after another so the patched connection never mixes variants. The explicit-solve
    # variant patches Page.goto per attempt, so its attempts run one at a time.
    for variant in args.variants.split(","):
        sem = asyncio.Semaphore(1 if variant == "explicit-solve" else args.concurrency)
        rows += await asyncio.gather(*(attempt(probe, variant, t, r, output, sem)
                                       for t in tasks for r in range(1, args.repetitions + 1)))
    (output / "results.json").write_text(json.dumps(rows, indent=2))
    print("Private evidence:", output)


if __name__ == "__main__":
    asyncio.run(main())

"""Replace failed Browserless attempts with recommended-setup reruns that reached content.

Usage:
    python stealth_bench/merge_recommended.py <main_run_dir> <setup_name> <rerun_dir_r1> [<rerun_dir_r2>]

Each rerun dir is a run.py output for one repetition of the main run (run with --repetitions 1 and the
failed task IDs of that repetition). Only main-run rows that were not "accessible" and whose rerun was
"accessible" are replaced. Every replaced row records the setup that produced it and its original
classification; the untouched main-run rows are kept in results.original.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run import summarize  # noqa: E402


def main() -> None:
    main_dir, setup, *rerun_dirs = sys.argv[1:]
    main_dir = Path(main_dir)
    original = json.loads((main_dir / "results.json").read_text())
    backup = main_dir / "results.original.json"
    if not backup.exists():
        backup.write_text(json.dumps(original, indent=2) + "\n")
    else:
        original = json.loads(backup.read_text())

    reruns = {}
    for repetition, rerun_dir in enumerate(rerun_dirs, start=1):
        for row in json.loads((Path(rerun_dir) / "results.json").read_text()):
            reruns[(row["task_id"], repetition)] = row

    merged, replaced = [], []
    for row in original:
        rerun = reruns.get((row["task_id"], row["repetition"]))
        if row["classification"] != "accessible" and rerun and rerun["classification"] == "accessible":
            new = {**row, "classification": "accessible", "score": rerun["score"], "configuration": setup,
                   "original_classification": row["classification"]}
            merged.append(new)
            replaced.append(new)
        else:
            merged.append({**row, "configuration": "browserless"})

    (main_dir / "results.json").write_text(json.dumps(merged, indent=2) + "\n")
    summary = summarize(merged)
    summary["replaced_with_recommended_setup"] = {
        "setup": setup, "attempts": len(replaced),
        "rows": [{"task_id": r["task_id"], "repetition": r["repetition"],
                  "original_classification": r["original_classification"]} for r in replaced],
    }
    summary["original_summary"] = summarize(original)
    (main_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()

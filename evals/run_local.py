"""Deterministic local eval harness for safety-critical behavior.

This intentionally does not call the model. LLM behavior should later get a
separate trace/eval suite once representative live runs are collected.
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "evals" / "results"
RESULTS.mkdir(parents=True, exist_ok=True)


def main() -> int:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q"],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "passed": proc.returncode == 0,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }
    (RESULTS / "latest.json").write_text(json.dumps(payload, indent=2))
    print(proc.stdout, end="")
    if proc.stderr:
        print(proc.stderr, file=sys.stderr, end="")
    return proc.returncode


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from route import route  # noqa: E402

cases = json.loads((ROOT / "evals" / "source-confusion.json").read_text())
failures = []
for case in cases:
    actual = route(case["question"])
    if actual != case["expectedSource"] or actual in case["forbiddenSources"]:
        failures.append((case["question"], case["expectedSource"], actual))
if failures:
    for question, expected, actual in failures:
        print(f"FAIL expected={expected} actual={actual}: {question}", file=sys.stderr)
    raise SystemExit(1)
print(f"source-confusion: {len(cases)}/{len(cases)} passed")


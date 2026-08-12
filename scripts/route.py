#!/usr/bin/env python3
"""Small explicit router used by evals; retrieval remains GBrain's job."""
from __future__ import annotations

import re
import sys

RULES = (
    ("gbrain-docs", ("gbrain", "knowledge source", "non-federated", "embedding")),
    ("paperclip-docs", ("paperclip", "control plane", "assign an issue", "company")),
    ("pipedream-docs", ("pipedream", "external app", "workflow", "integration")),
    ("hermes-docs", ("hermes", "agent runtime", "telegram", "gateway", "skill")),
    ("evaos-help", ("evaos", "support escalation", "safe details", "diagnostic")),
)


def route(question: str) -> str | None:
    normalized = re.sub(r"\s+", " ", question.casefold())
    scores = [
        (sum(1 for term in terms if term in normalized), source_id)
        for source_id, terms in RULES
    ]
    best = max(score for score, _ in scores)
    winners = [source_id for score, source_id in scores if score == best and score > 0]
    return winners[0] if len(winners) == 1 else None


if __name__ == "__main__":
    result = route(" ".join(sys.argv[1:]))
    if result is None:
        raise SystemExit(2)
    print(result)


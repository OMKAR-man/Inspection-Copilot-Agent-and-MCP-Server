"""Deterministic, explainable grading rules. The agent calls this as a tool and never invents grades."""
from __future__ import annotations

TYPE_WEIGHT = {"scratch": 1, "discoloration": 1, "dent": 2, "crack": 3}
GRADE_LIMITS = [(0, "A"), (4, "B"), (10, "C")]  # score <= limit -> grade; anything above -> D
CRITICAL_SEVERITY = 3


def grade(defects: list[dict]) -> dict:
    reasons: list[str] = []
    for d in defects:
        if d["type"] == "crack" and d["severity"] >= CRITICAL_SEVERITY:
            reasons.append(f"severity {d['severity']} crack on {d['location']} forces grade D")
            return {"grade": "D", "score": None, "reasons": reasons}
    score = sum(TYPE_WEIGHT.get(d["type"], 1) * d["severity"] for d in defects)
    for limit, letter in GRADE_LIMITS:
        if score <= limit:
            reasons.append(f"weighted defect score {score} <= {limit}")
            return {"grade": letter, "score": score, "reasons": reasons}
    reasons.append(f"weighted defect score {score} exceeds {GRADE_LIMITS[-1][0]}")
    return {"grade": "D", "score": score, "reasons": reasons}

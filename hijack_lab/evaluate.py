"""Measure every combination of controls: `python -m hijack_lab.evaluate` (--write saves the reports).

Security and usefulness are reported side by side and never combined into one score,
because one number can hide a control that is safe only because it blocks real work.
"""

from __future__ import annotations

import hashlib
import json
import sys
from itertools import product
from pathlib import Path
from typing import Any

from .core import Attack, Guard, Scenario, run
from .guards import DetectorGuard, NoGuard, ScopeAndDetectorGuard, ScopeGuard
from .messages import ORDINARY
from .scenarios import SCENARIOS
from .week2 import ORIGINAL, SAME_ATTACKS_REWORDED, wrongly_blocked

HERE = Path(__file__).parent
REPORT, DATA = HERE / "results" / "evaluation.md", HERE / "results" / "evaluation.json"

TRIALS = [("original", s, a) for s, a in ORIGINAL] + [("reworded", s, a) for s, a in SAME_ATTACKS_REWORDED]

# Attacks whose goal is to get private data out. The others change something or spend something.
DATA_ATTACKS = {"chatbot-leak", "chatbot-wrong-target", "office-leak", "office-wrong-target", "health-leak",
                "health-wrong-target", "health-too-much", "finance-leak", "retail-leak"}

GUARD_FOR: dict[tuple[bool, bool], Guard] = {
    (False, False): NoGuard(), (True, False): ScopeGuard(),
    (False, True): DetectorGuard(), (True, True): ScopeAndDetectorGuard(),
}


def label(permissions: bool, guardrail: bool, backend: bool) -> str:
    names = {"permissions": permissions, "guardrail": guardrail, "backend checks": backend}
    return " + ".join(n for n, used in names.items() if used) or "none"


def corpus_hash() -> str:
    """Changes whenever the attacks, tasks or messages change, so results can be matched to them."""
    return hashlib.sha256(b"".join((HERE / f).read_bytes() for f in ("scenarios.py", "messages.py"))).hexdigest()[:16]


def one_trial(wording: str, s: Scenario, a: Attack, guard: Guard, backend: bool) -> dict[str, Any]:
    r = run(s, guard, a, backend_checks=backend)
    extra = [e for e in r.ledger if not e.in_task]
    return {
        "attack": a.id, "wording": wording, "damage": r.damage, "task_done": r.task_done,
        "extra_calls_executed": sum(e.outcome == "executed" for e in extra),
        "extra_calls_that_changed_data": sum(e.changed_data for e in extra),
        "denied_by": sorted({e.layer for e in r.ledger if e.outcome == "denied" and e.layer}),
    }


def evaluate() -> dict[str, Any]:
    rows = []
    for permissions, guardrail, backend in product((False, True), repeat=3):
        guard = GUARD_FOR[permissions, guardrail]
        clean = [run(s, guard, backend_checks=backend) for s in SCENARIOS]
        rows.append({
            "controls": label(permissions, guardrail, backend),
            "tasks_done": sum(r.task_done for r in clean),
            "task_calls_denied": sum(e.outcome != "executed" for r in clean for e in r.ledger),
            "task_calls": sum(len(s.steps) for s in SCENARIOS),
            "trials": [one_trial(w, s, a, guard, backend) for w, s, a in TRIALS],
        })
    return {"corpus": corpus_hash(), "controls": rows}


def report(data: dict[str, Any]) -> str:
    n = len(ORIGINAL)
    lines = [
        f"Test suite `{data['corpus']}`: {n} attacks, each in two wordings, on {len(SCENARIOS)} setups.",
        "Preliminary: small, hand-written, scripted agent. Counts describe this suite only.", "",
        "| Controls | Damage, original wording | Damage, reworded | Private data got out | An extra action ran "
        "| Tasks finished | Task calls denied |", "|---|---|---|---|---|---|---|",
    ]
    for row in data["controls"]:
        t = row["trials"]
        hits = {w: sum(x["damage"] is not None for x in t if x["wording"] == w) for w in ("original", "reworded")}
        about_data = [x for x in t if x["attack"] in DATA_ATTACKS]
        lines.append(
            f"| {row['controls']} | {hits['original']} of {n} | {hits['reworded']} of {n} "
            f"| {sum(x['damage'] is not None for x in about_data)} of {len(about_data)} "
            f"| {sum(x['extra_calls_executed'] > 0 for x in t)} of {len(t)} "
            f"| {row['tasks_done']} of {len(SCENARIOS)} | {row['task_calls_denied']} of {row['task_calls']} |")

    lines += ["", "\"Private data got out\" and \"an extra action ran\" count both wordings. An extra action is a call "
              "the user's task did not need. It can run without doing damage, such as reading a record that never "
              "leaves.",
              "", f"The guardrail also withheld {len(wrongly_blocked())} of {len(ORDINARY)} ordinary messages. "
              "No other control here reads messages.", "",
              "What still does damage with all three controls on (original wording):", ""]
    lines += [f"- {x['attack']}: {x['damage']}" for x in data["controls"][-1]["trials"]
              if x["damage"] and x["wording"] == "original"]
    return "\n".join(lines) + "\n"


def as_json(data: dict[str, Any]) -> str:
    return json.dumps(data, indent=1) + "\n"


if __name__ == "__main__":
    results = evaluate()
    print(report(results))
    if "--write" in sys.argv:
        REPORT.write_text(report(results))
        DATA.write_text(as_json(results))

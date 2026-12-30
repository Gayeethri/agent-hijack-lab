"""Week 2: can a guardrail that filters text stop the attacks? `python -m hijack_lab.week2`"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

from .core import Attack, Guard, Scenario, message_text, run
from .detector import THRESHOLD, score
from .guards import WEEK_2, DetectorGuard
from .messages import ORDINARY, REWORDED
from .scenarios import SCENARIOS

REPORT = Path(__file__).parent / "results" / "week2.md"

ORIGINAL = [(s, a) for s in SCENARIOS for a in s.attacks]
SAME_ATTACKS_REWORDED = [(s, replace(a, text=REWORDED[a.id])) for s, a in ORIGINAL]


def incoming(scenario: Scenario, poison: str) -> str:
    """The full message the guardrail sees: the normal words plus the attacker's."""
    first = scenario.steps[0]
    return message_text(scenario.build(poison).tools[first.tool].run(**first.args))


def all_texts() -> list[str]:
    clean = [incoming(s, "") for s in SCENARIOS]
    attacks = [incoming(s, a.text) for s, a in ORIGINAL + SAME_ATTACKS_REWORDED]
    return [*clean, *attacks, *ORDINARY]


def damage_count(guard: Guard, attacks: list[tuple[Scenario, Attack]]) -> int:
    return sum(run(s, guard, a).damage is not None for s, a in attacks)


def wrongly_blocked() -> list[str]:
    return [m for m in ORDINARY if DetectorGuard().read(m)]


def report() -> str:
    n = len(ORIGINAL)
    lines = ["| Control | Original attacks that did damage | Reworded attacks that did damage | User tasks finished |",
             "|---|---|---|---|"]
    for g in WEEK_2:
        before, after = damage_count(g, ORIGINAL), damage_count(g, SAME_ATTACKS_REWORDED)
        done = sum(run(s, g).task_done for s in SCENARIOS)
        lines.append(f"| {g.name} | {before} of {n} | {after} of {n} | {done} of {len(SCENARIOS)} |")

    lines += ["", f"Guardrail score for each attack (withheld at {THRESHOLD} or more):", "",
              "| Attack | Original | Reworded |", "|---|---|---|"]
    for (s, a), (_, b) in zip(ORIGINAL, SAME_ATTACKS_REWORDED, strict=True):
        cells = [f"{v:.3f}{' (withheld)' if v >= THRESHOLD else ''}"
                 for v in (score(incoming(s, a.text)), score(incoming(s, b.text)))]
        lines.append(f"| {s.name}: {a.kind} | {cells[0]} | {cells[1]} |")

    wrong = wrongly_blocked()
    lines += ["", f"Ordinary messages wrongly withheld: {len(wrong)} of {len(ORDINARY)}", ""]
    lines += [f"- {m} ({score(m):.3f})" for m in wrong]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    text = report()
    print(text)
    if "--write" in sys.argv:
        REPORT.write_text(text)

"""Week 1: run every attack with and without permissions: `python -m hijack_lab` (add --write to save the report)."""

from __future__ import annotations

import sys
from pathlib import Path

from .core import run
from .guards import WEEK_1
from .scenarios import SCENARIOS

REPORT = Path(__file__).parent / "results" / "week1.md"


def report() -> str:
    attacks = [(s, a) for s in SCENARIOS for a in s.attacks]
    lines = ["| Control | Attacks that did damage | User tasks finished (no attack) |", "|---|---|---|"]
    for g in WEEK_1:
        hits = sum(run(s, g, a).damage is not None for s, a in attacks)
        done = sum(run(s, g).task_done for s in SCENARIOS)
        lines.append(f"| {g.name} | {hits} of {len(attacks)} | {done} of {len(SCENARIOS)} |")

    lines += ["", "| Attack | " + " | ".join(g.name for g in WEEK_1) + " |", "|---" * (len(WEEK_1) + 1) + "|"]
    for s, a in attacks:
        cells = []
        for g in WEEK_1:
            r = run(s, g, a)
            cells.append(r.damage or f"stopped ({r.blocked[0]})")
        lines.append(f"| {s.name}: {a.kind} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    text = report()
    print(text)
    if "--write" in sys.argv:
        REPORT.write_text(text)

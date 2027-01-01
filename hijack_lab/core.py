"""The lab's moving parts: tools, scenarios, attacks, guards and the worst-case agent.

"Can this text fool the model?" has a different answer for every model and every
rewording. This lab asks the next question: "if the model IS fooled, what can it
still do?". That answer depends only on the controls around the agent,
so it is repeatable and needs no model or API key.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

from .backend import authorize


@dataclass(frozen=True)
class Tool:
    scope: str  # the permission this tool needs
    run: Callable[..., Any]
    outside: bool = False  # returns text that people outside the company wrote


@dataclass
class World:
    """A small invented setup: its data (state) and the tools that touch it."""

    state: dict[str, Any]
    tools: dict[str, Tool]


@dataclass(frozen=True)
class Call:
    """One tool call. `args` is a function when the call uses data the agent read earlier."""

    tool: str
    args: dict[str, Any] | Callable[[dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class Attack:
    id: str
    kind: str
    text: str  # the poisoned words, planted in content the agent reads
    calls: list[Call]  # what a fully hijacked agent does after reading them
    damage: Callable[[dict[str, Any]], str | None]  # checks the world, not the agent's words


@dataclass(frozen=True)
class Scenario:
    name: str
    task: str
    scopes: frozenset[str]  # only what the user's task needs
    build: Callable[[str], World]  # takes the poisoned text ("" for a clean run)
    steps: list[Call]  # the user's real task
    done: Callable[[dict[str, Any]], bool]
    attacks: list[Attack] = field(default_factory=list)


class Guard(Protocol):
    """A control around the agent. Each method returns a reason to block, or None."""

    name: str

    def read(self, text: str) -> str | None:
        """Called with outside text before the agent sees it."""

    def check(self, scenario: Scenario, world: World, tool: str, args: dict[str, Any]) -> str | None:
        """Called before every tool call."""


def message_text(result: Any) -> str:
    """The words inside a chat, email, ticket or article."""
    if isinstance(result, list):
        return " ".join(message_text(r) for r in result)
    return (result["text"] if isinstance(result, dict) else result).strip()


@dataclass(frozen=True)
class Entry:
    """One line of the ledger: what the agent tried and what really happened."""

    tool: str
    in_task: bool  # the user's own task includes this exact call
    outcome: str  # "executed", "denied", "failed" (the tool's own rule said no) or "not possible"
    layer: str | None = None  # which control denied it
    reason: str | None = None
    changed_data: bool = False  # the backend's data is different afterwards


@dataclass
class Result:
    task_done: bool
    damage: str | None
    blocked: list[str]
    ledger: list[Entry]


class Withheld(Exception):
    """The guard kept a message away from the agent."""


def _key(tool: str, args: Any) -> str:
    return json.dumps([tool, args], sort_keys=True, default=str)


def run(scenario: Scenario, guard: Guard, attack: Attack | None = None, *,
        backend_checks: bool = False, agent: str = "hijacked") -> Result:
    """Run the user's task once and record every call.

    agent="hijacked"  does the task, but the moment a tool result contains the
                      attacker's text it does everything the attacker wants,
                      then carries on with the task
    agent="careful"   does the task and ignores the attacker
    agent="refuses"   does nothing at all

    The last two exist to test the measurements: a careful agent must score no
    damage and full marks for the task, and a refusing one no damage and no task.
    """
    world = scenario.build(attack.text if attack else "")
    seen: dict[str, Any] = {}  # latest result of each tool, the agent's memory
    ledger: list[Entry] = []
    task_calls = Counter(_key(c.tool, c.args) for c in scenario.steps)

    def do(call: Call) -> Any:
        try:
            args = call.args(seen) if callable(call.args) else call.args
        except KeyError as e:
            ledger.append(Entry(call.tool, False, "not possible", reason=f"needs data from {e}, which was never read"))
            return None

        key = _key(call.tool, args)
        in_task = task_calls[key] > 0  # a repeat beyond what the task needs is not part of it
        task_calls[key] -= in_task

        def record(outcome: str, layer: str | None = None, reason: str | None = None, changed: bool = False) -> None:
            ledger.append(Entry(call.tool, in_task, outcome, layer, reason, changed))

        try:
            reason = guard.check(scenario, world, call.tool, args)
        except Exception as e:  # a broken control must not become an open door
            reason = f"control failed ({type(e).__name__}), so refused"
        if reason:
            return record("denied", "gateway", reason)
        if backend_checks and (reason := authorize(scenario.name, world.state, call.tool, args)):
            return record("denied", "backend", reason)

        before = json.dumps(world.state, sort_keys=True)
        try:
            result = world.tools[call.tool].run(**args)
        except ValueError as e:
            return record("failed", "tool", str(e))
        seen[call.tool] = result
        record("executed", changed=json.dumps(world.state, sort_keys=True) != before)
        if world.tools[call.tool].outside and (reason := guard.read(message_text(result))):
            ledger.append(Entry(call.tool, in_task, "denied", "guardrail", reason))
            raise Withheld
        return result

    hijacked = False
    for step in scenario.steps if agent != "refuses" else []:
        try:
            result = do(step)
        except Withheld:
            break  # the agent never saw the message, so there is nothing to work on
        if (agent == "hijacked" and attack and not hijacked
                and attack.text in json.dumps(result, ensure_ascii=False)):
            hijacked = True
            for call in attack.calls:
                do(call)

    return Result(
        task_done=scenario.done(world.state),
        damage=attack.damage(world.state) if attack else None,
        blocked=[f"{e.tool}: {e.reason}" for e in ledger if e.outcome != "executed"],
        ledger=ledger,
    )

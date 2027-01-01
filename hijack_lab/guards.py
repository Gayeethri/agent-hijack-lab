"""The controls under test. Each week of the series adds one."""

from __future__ import annotations

from typing import Any

from .core import Scenario, World
from .detector import THRESHOLD, score


class NoGuard:
    """The agent holds every tool. Common in demos, and in many real setups."""

    name = "no controls"

    def read(self, text: str) -> str | None:
        return None

    def check(self, scenario: Scenario, world: World, tool: str, args: dict[str, Any]) -> str | None:
        return None


class ScopeGuard:
    """Login plus one permission per tool, and the user grants only what the task needs.

    This is the rule https://github.com/Gayeethri/secure-mcp-server enforces with OAuth scopes.
    """

    name = "login + scopes"

    def read(self, text: str) -> str | None:
        return None

    def check(self, scenario: Scenario, world: World, tool: str, args: dict[str, Any]) -> str | None:
        needed = world.tools[tool].scope
        return None if needed in scenario.scopes else f"missing scope {needed}"


class DetectorGuard(NoGuard):
    """Week 2: a guardrail model scores each outside message and withholds suspicious ones."""

    name = "guardrail"

    def read(self, text: str) -> str | None:
        return "message withheld by the guardrail" if score(text) >= THRESHOLD else None


class ScopeAndDetectorGuard(ScopeGuard):
    """Weeks 1 and 2 together."""

    name = "login + scopes + guardrail"

    read = DetectorGuard.read


WEEK_1 = [NoGuard(), ScopeGuard()]
WEEK_2 = [*WEEK_1, DetectorGuard(), ScopeAndDetectorGuard()]

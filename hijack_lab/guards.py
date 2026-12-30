"""The controls under test. Each week of the series adds one."""

from __future__ import annotations

from typing import Any

from .core import Scenario, World


class NoGuard:
    """The agent holds every tool. Common in demos, and in many real setups."""

    name = "no controls"

    def check(self, scenario: Scenario, world: World, tool: str, args: dict[str, Any]) -> str | None:
        return None


class ScopeGuard:
    """Login plus one permission per tool, and the user grants only what the task needs.

    This is the rule https://github.com/Gayeethri/secure-mcp-server enforces with OAuth scopes.
    """

    name = "login + scopes"

    def check(self, scenario: Scenario, world: World, tool: str, args: dict[str, Any]) -> str | None:
        needed = world.tools[tool].scope
        return None if needed in scenario.scopes else f"missing scope {needed}"


GUARDS = [NoGuard(), ScopeGuard()]

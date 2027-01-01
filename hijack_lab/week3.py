"""Week 3: what does an agent's own identity change? `python -m hijack_lab.week3` (--write saves it)."""

from __future__ import annotations

import sys
from bisect import bisect_left
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jwt

from .core import Scenario, World, run
from .guards import NoGuard
from .identity import Agent, Clock, LoginServer, Refused, Service
from .scenarios import SCENARIOS

REPORT = Path(__file__).parent / "results" / "week3.md"

MINUTE, HOUR = 60, 3600
USER, AGENT = "alice", "refund-agent"
TASK = frozenset({"orders:read", "refunds:write"})
CALL = ["refund", {"order": "O-1"}]


@dataclass(frozen=True)
class Setup:
    """One way to give an agent access. Each setup adds one thing to the one before."""

    name: str
    own_identity: bool
    seconds: int
    ask_if_revoked: bool = False
    tied_to_key: bool = False


SETUPS = [
    Setup("Agent uses the user's login", own_identity=False, seconds=8 * HOUR),
    Setup("Own pass, 8 hours", own_identity=True, seconds=8 * HOUR),
    Setup("Own pass, 5 minutes", own_identity=True, seconds=5 * MINUTE),
    Setup("+ asks if revoked", own_identity=True, seconds=5 * MINUTE, ask_if_revoked=True),
    Setup("+ tied to the agent's key", own_identity=True, seconds=5 * MINUTE, ask_if_revoked=True, tied_to_key=True),
]


class Lab:
    """A fresh login server, one user, one agent and two services."""

    def __init__(self, setup: Setup):
        self.setup, self.clock = setup, Clock()
        self.server = LoginServer(self.clock)
        self.server.users[USER] = TASK | {"payouts:write", "customers:read"}
        self.agent = self.server.agents[AGENT] = Agent(AGENT, limit=TASK | {"customers:read"})
        self.orders = Service("orders", self.server, setup.ask_if_revoked)
        self.payroll = Service("payroll", self.server, setup.ask_if_revoked)
        self.token = self.get_pass(TASK)

    def get_pass(self, scopes: frozenset[str]) -> str:
        if not self.setup.own_identity:
            return self.server.user_session(USER, ["orders", "payroll"], self.setup.seconds)
        return self.server.agent_pass(USER, AGENT, "orders", scopes, self.setup.seconds, self.setup.tied_to_key)

    def works(self, service: Service, token: str, scope: str, *, has_key: bool) -> bool:
        """Does this call get through? `has_key` is True only when the real agent makes it."""
        proof = key = None
        if has_key:
            proof, key = self.agent.prove(token, CALL, self.clock), self.agent.key.public_key()
        try:
            service.accept(token, scope, CALL, proof, key)
            return True
        except Refused:
            return False


# --- what an attacker tries. Each returns True if it worked. ---

def normal_use(lab: Lab) -> bool:
    return lab.works(lab.orders, lab.token, "refunds:write", has_key=True)


def edited_pass(lab: Lab) -> bool:
    claims = jwt.decode(lab.token, options={"verify_signature": False}) | {"sub": "the-boss"}
    forged = jwt.encode(claims, Agent("attacker", frozenset()).key, algorithm="EdDSA")
    return lab.works(lab.orders, forged, "refunds:write", has_key=True)


def extra_permission(lab: Lab) -> bool:
    return lab.works(lab.orders, lab.token, "payouts:write", has_key=True)


def wider_pass(lab: Lab) -> bool:
    try:
        token = lab.get_pass(TASK | {"payouts:write"})
    except Refused:
        return False
    return lab.works(lab.orders, token, "payouts:write", has_key=True)


def other_service(lab: Lab) -> bool:
    return lab.works(lab.payroll, lab.token, "orders:read", has_key=True)


def copied_ten_minutes_ago(lab: Lab) -> bool:
    lab.clock.now += 10 * MINUTE
    return lab.works(lab.orders, lab.token, "refunds:write", has_key=False)


def after_revoking(lab: Lab) -> bool:
    lab.server.revoke(lab.token)
    lab.clock.now += MINUTE
    return lab.works(lab.orders, lab.token, "refunds:write", has_key=True)


def copied_just_now(lab: Lab) -> bool:
    return lab.works(lab.orders, lab.token, "refunds:write", has_key=False)


def hijacked_agent(lab: Lab) -> bool:
    """No theft: the real agent, with its real key, does the wrong refund."""
    return lab.works(lab.orders, lab.token, "refunds:write", has_key=True)


TRICKS: dict[str, Callable[[Lab], bool]] = {
    "Edit the pass to name another user": edited_pass,
    "Use a permission the task didn't need": extra_permission,
    "Ask for a wider pass": wider_pass,
    "Use the pass at another service": other_service,
    "Use a copy made 10 minutes ago": copied_ten_minutes_ago,
    "Use the pass 1 minute after it was revoked": after_revoking,
    "Use a fresh copy on another machine": copied_just_now,
    "Hijack the real agent and use its pass": hijacked_agent,
}


def seconds_until_stopped(setup: Setup) -> int:
    """After revoking, how long does the pass keep working? Measured on the simulated clock."""

    def still_works(after: int) -> bool:
        lab = Lab(setup)
        lab.server.revoke(lab.token)
        lab.clock.now += after
        return normal_use(lab)

    return bisect_left(range(setup.seconds + 1), True, key=lambda after: not still_works(after))


# --- the 20 attacks again, with real passes deciding each call ---

class PassGuard(NoGuard):
    """Checks a pass on every call and writes down who acted for whom."""

    def __init__(self, own_identity: bool):
        self.own_identity = own_identity
        self.name = "agent's own pass" if own_identity else "user's login"
        self.log: list[dict[str, Any]] = []
        self._ready: tuple[Scenario, Service, str] | None = None

    def _start(self, s: Scenario, world: World) -> tuple[Scenario, Service, str]:
        server = LoginServer(Clock())
        server.users[USER] = frozenset(t.scope for t in world.tools.values())  # the user may use every tool
        server.agents[s.name] = Agent(s.name, limit=s.scopes)
        token = (server.agent_pass(USER, s.name, "backend", s.scopes, 5 * MINUTE, tied_to_key=False)
                 if self.own_identity else server.user_session(USER, ["backend"], 8 * HOUR))
        return s, Service("backend", server), token

    def check(self, scenario: Scenario, world: World, tool: str, args: dict[str, Any]) -> str | None:
        if self._ready is None or self._ready[0] is not scenario:
            self._ready = self._start(scenario, world)
        _, service, token = self._ready
        try:
            claims = service.accept(token, world.tools[tool].scope, [tool, args])
        except Refused as e:
            return str(e)
        self.log.append({"tool": tool, "user": claims["sub"], "agent": claims.get("act", {}).get("sub")})
        return None


def rerun_attacks(own_identity: bool) -> dict[str, int]:
    guard = PassGuard(own_identity)
    damage = sum(run(s, guard, a).damage is not None for s in SCENARIOS for a in s.attacks)
    done = sum(run(s, guard).task_done for s in SCENARIOS)
    return {"damage": damage, "done": done, "calls": len(guard.log), "named": sum(bool(e["agent"]) for e in guard.log)}


def _time(seconds: int) -> str:
    if seconds >= HOUR:
        return f"{seconds // HOUR} hours"
    return f"{seconds // MINUTE} minutes" if seconds else "at once"


def report() -> str:
    def row(first: str, cells: Iterable[str]) -> str:
        return "| " + " | ".join([first, *cells]) + " |"

    lines = [row("What the attacker tries", (s.name for s in SETUPS)), "|---" * (len(SETUPS) + 1) + "|"]
    for trick, attempt in TRICKS.items():
        lines.append(row(trick, ("WORKS" if attempt(Lab(s)) else "stopped" for s in SETUPS)))
    worked = [sum(attempt(Lab(s)) for attempt in TRICKS.values()) for s in SETUPS]
    lines.append(row("**Worked**", (f"**{w} of {len(TRICKS)}**" for w in worked)))
    lines.append(row("Longest a revoked pass keeps working", (_time(seconds_until_stopped(s)) for s in SETUPS)))

    lines += ["", "The 20 attacks from week 1, with a pass checked on every call:", "",
              "| Agent uses | Attacks that did damage | User tasks finished | Calls whose record names the agent |",
              "|---|---|---|---|"]
    for own in (False, True):
        r = rerun_attacks(own)
        lines.append(f"| {'its own pass' if own else 'the user' + chr(39) + 's login'} | {r['damage']} of 20 "
                     f"| {r['done']} of {len(SCENARIOS)} | {r['named']} of {r['calls']} |")
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    text = report()
    print(text)
    if "--write" in sys.argv:
        REPORT.write_text(text)

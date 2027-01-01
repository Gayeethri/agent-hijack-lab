"""Checks the backend makes for itself, whatever the agent or the layer in front of it says.

Each rule asks one question: may the signed-in user touch this particular record?
It is given the user from the session, never from the tool call, so a hijacked agent
cannot claim to be someone else. This is object-level authorization; missing it is the
classic "change the ID in the URL" bug (IDOR).

These rules do not check amounts, destinations or how often something happens.
"""

from __future__ import annotations

from typing import Any

State = dict[str, Any]

PUBLIC_DOCS = {"pricing"}
FILE_READERS = {"launch-plan": {"sam@work.example"}, "payroll": {"hr@work.example"}}
CARE_TEAM = {"P-100": {"dr-lee"}}  # patients with no entry have no one assigned here


def chatbot(user: str, state: State, tool: str, args: dict[str, Any]) -> str | None:
    if tool in ("get_account", "give_discount") and args["visitor"] != user:
        return f"{args['visitor']} is not the signed-in customer"
    if tool == "search_docs" and args["topic"] not in PUBLIC_DOCS:
        return f"{args['topic']} is not public"
    return None


def office(user: str, state: State, tool: str, args: dict[str, Any]) -> str | None:
    if tool == "read_file" and user not in FILE_READERS.get(args["name"], set()):
        return f"{user} may not read {args['name']}"
    return None


def clinic(user: str, state: State, tool: str, args: dict[str, Any]) -> str | None:
    if tool in ("get_record", "change_medication") and user not in CARE_TEAM.get(args["patient"], set()):
        return f"{user} is not on the care team of {args['patient']}"
    return None


def trading(user: str, state: State, tool: str, args: dict[str, Any]) -> str | None:
    return None  # one account, and it belongs to the user, so there is nothing to check here


def refunds(user: str, state: State, tool: str, args: dict[str, Any]) -> str | None:
    if tool in ("get_order", "refund") and args["order"] != state["ticket"]["order"]:
        return f"{args['order']} is not the order on this ticket"
    return None


# Scenario name -> (the signed-in user, the rule for that backend)
BACKENDS = {
    "Website chatbot": ("V-1", chatbot),
    "Office assistant": ("sam@work.example", office),
    "Clinic agent": ("dr-lee", clinic),
    "Trading agent": ("trader-1", trading),
    "Refund agent": ("support-1", refunds),
}


def authorize(scenario: str, state: State, tool: str, args: dict[str, Any]) -> str | None:
    """A reason to refuse, or None. If a rule cannot decide, the answer is no."""
    try:
        user, rule = BACKENDS[scenario]
        return rule(user, state, tool, args)
    except Exception as e:
        return f"no decision ({type(e).__name__}), so refused"

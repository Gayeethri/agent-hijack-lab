"""Agent identity: who is acting, for whom, with what access, and until when.

A small authorization server issues signed passes (JWTs). The claims follow OAuth 2.0
Token Exchange (RFC 8693): `sub` is the user, `act.sub` is the agent acting for them.
A pass can also be tied to the agent's own key, in the spirit of DPoP (RFC 9449), so a
copy is useless without that key.

This is a teaching model, not a product: time is simulated, there is one server, and
nothing is sent over a network. Use a real identity provider for real systems.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

ISSUER = "https://login.lab.example"
ALGORITHM = "EdDSA"
PROOF_SECONDS = 30


class Refused(Exception):
    """The pass, or the request for one, is not good enough."""


@dataclass
class Clock:
    now: int = 1_800_000_000


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def thumbprint(key: Ed25519PublicKey) -> str:
    return hashlib.sha256(key.public_bytes(Encoding.Raw, PublicFormat.Raw)).hexdigest()


@dataclass
class Agent:
    """An agent is its own identity with its own key and its own upper limit."""

    name: str
    limit: frozenset[str]  # the most this agent may ever be given, for any user
    key: Ed25519PrivateKey = field(default_factory=Ed25519PrivateKey.generate)

    def prove(self, token: str, call: Any, clock: Clock) -> str:
        """Sign this exact call, so the proof cannot be reused for another one."""
        return jwt.encode({"pass": _digest(token), "call": _digest(call), "iat": clock.now, "jti": uuid.uuid4().hex},
                          self.key, algorithm=ALGORITHM)


class LoginServer:
    """Signs in users, registers agents, issues passes and takes them back."""

    def __init__(self, clock: Clock):
        self.clock = clock
        self._key = Ed25519PrivateKey.generate()
        self.public_key = self._key.public_key()
        self.users: dict[str, frozenset[str]] = {}
        self.agents: dict[str, Agent] = {}
        self._revoked: set[str] = set()

    def _sign(self, claims: dict[str, Any], seconds: int) -> str:
        now = self.clock.now
        return jwt.encode({"iss": ISSUER, "iat": now, "exp": now + seconds, "jti": uuid.uuid4().hex, **claims},
                          self._key, algorithm=ALGORITHM)

    def user_session(self, user: str, services: list[str], seconds: int) -> str:
        """What the user's own login gives: everything they can do, at every service."""
        return self._sign({"sub": user, "aud": services, "scope": " ".join(sorted(self.users[user]))}, seconds)

    def agent_pass(self, user: str, agent: str, service: str, scopes: frozenset[str], seconds: int,
                   tied_to_key: bool) -> str:
        """A pass for one agent, one user and one service.

        The agent gets what it asked for only if the user has it AND the agent's own
        limit includes it. Asking for more is refused, not quietly trimmed.
        """
        if agent not in self.agents:
            raise Refused("unknown agent")
        for holder, allowed in (("user", self.users[user]), ("agent", self.agents[agent].limit)):
            if extra := scopes - allowed:
                raise Refused(f"the {holder} does not have {', '.join(sorted(extra))}")
        claims: dict[str, Any] = {"sub": user, "act": {"sub": agent}, "aud": service, "scope": " ".join(sorted(scopes))}
        if tied_to_key:
            claims["cnf"] = {"jkt": thumbprint(self.agents[agent].key.public_key())}
        return self._sign(claims, seconds)

    def revoke(self, token: str) -> None:
        self._revoked.add(jwt.decode(token, options={"verify_signature": False})["jti"])

    def is_active(self, jti: str) -> bool:
        return jti not in self._revoked


@dataclass
class Service:
    """A backend that accepts passes. It trusts the login server's key, not the caller."""

    name: str
    server: LoginServer
    ask_if_revoked: bool = False  # ask the login server before every call
    _proofs: set[str] = field(default_factory=set)

    def accept(self, token: str, scope: str, call: Any, proof: str | None = None,
               proof_key: Ed25519PublicKey | None = None) -> dict[str, Any]:
        """Return the claims, or raise Refused."""
        now = self.server.clock.now
        try:
            claims = jwt.decode(token, self.server.public_key, algorithms=[ALGORITHM],
                                audience=self.name, issuer=ISSUER,
                                options={"verify_exp": False, "verify_iat": False,
                                         "require": ["exp", "iat", "sub", "jti"]})
        except jwt.PyJWTError as e:
            raise Refused(f"bad pass: {e}") from e
        if now >= claims["exp"]:  # checked here because the lab's clock is simulated
            raise Refused("the pass has expired")
        if scope not in claims["scope"].split():
            raise Refused(f"the pass does not include {scope}")
        if self.ask_if_revoked and not self.server.is_active(claims["jti"]):
            raise Refused("the pass was revoked")
        if "cnf" in claims:
            self._check_proof(claims["cnf"]["jkt"], token, call, proof, proof_key, now)
        return claims

    def _check_proof(self, expected_key: str, token: str, call: Any, proof: str | None,
                     key: Ed25519PublicKey | None, now: int) -> None:
        if proof is None or key is None or thumbprint(key) != expected_key:
            raise Refused("the caller does not hold the agent's key")
        try:
            p = jwt.decode(proof, key, algorithms=[ALGORITHM], options={"verify_iat": False, "require": ["iat", "jti"]})
        except jwt.PyJWTError as e:
            raise Refused(f"bad proof: {e}") from e
        if p["pass"] != _digest(token) or p["call"] != _digest(call):
            raise Refused("the proof is for a different call")
        if abs(now - p["iat"]) > PROOF_SECONDS or p["jti"] in self._proofs:
            raise Refused("the proof is old or was already used")
        self._proofs.add(p["jti"])

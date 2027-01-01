# Week 3: the agent gets its own identity

**Code:** [`identity.py`](../hijack_lab/identity.py), [`week3.py`](../hijack_lab/week3.py). **Tests:** [`tests/test_week3.py`](../tests/test_week3.py). **Numbers:** [`week3.md`](../hijack_lab/results/week3.md).

## The problem

The quickest way to connect an agent is to let it use your login. It works, and it means:

- the agent can do everything you can, not just the task
- the logs say **you** did it
- if the login is copied, it works anywhere until it runs out

## The idea

Give the agent a pass of its own. The pass names both the user and the agent, and it is limited.

```mermaid
sequenceDiagram
    participant U as User
    participant L as Login server
    participant A as Agent
    participant S as Orders service
    U->>L: signs in and allows this task
    A->>L: asks for a pass: orders only, refund only, 5 minutes
    L->>L: does the user have this? may this agent have it?
    L-->>A: signed pass: user alice, agent refund-agent
    A->>S: call + pass + proof signed with the agent's key
    S->>S: signature, service, expiry, permission
    S->>L: still valid?
    S-->>A: result, logged as "refund-agent for alice"
```

| In the pass | Question it answers | Standard it follows |
|---|---|---|
| `sub` and `act.sub` | Who is this for, and who is acting? | RFC 8693, token exchange |
| `aud` | Which service may accept it? | RFC 7519 |
| `scope` | What may it do? | OAuth scopes |
| `exp` | Until when? | RFC 7519 |
| `cnf.jkt` | Whose key must sign each call? | Same idea as RFC 9449, DPoP |

An agent never gets more than the user has, and never more than that agent's own limit. Asking for more is refused, not quietly trimmed.

## Result: what a stolen pass can do

Each column adds one protection to the one before.

| What the attacker tries | User's login | Own pass, 8 hours | Own pass, 5 minutes | + asks if revoked | + tied to the agent's key |
|---|---|---|---|---|---|
| Worked | 7 of 8 | 4 of 8 | 3 of 8 | 2 of 8 | 1 of 8 |
| Longest a revoked pass keeps working | 8 hours | 8 hours | 5 minutes | at once | at once |

The [full table](../hijack_lab/results/week3.md) shows all eight tricks.

## Result: what a hijacked agent can do

| Agent uses | Attacks that did damage | Calls whose record names the agent |
|---|---|---|
| The user's login | 20 of 20 | 0 of 708 |
| Its own pass | 14 of 20 | 702 of 702 |

14 is the same number permissions gave in week 1. **The agent's identity did not stop a single extra attack.** The one trick nothing stops is the last one: hijack the real agent and let it use its real pass.

That is not a failure of identity. Identity answers "who is acting, for whom, until when?". It does not answer "is this the right refund?". What it adds is a smaller window for thieves, a way to cut off one agent without logging out the user, and a record that names who did it.

## Four questions

| Question | Answer |
|---|---|
| What threat does it address? | A copied or over-powerful login, and logs that blame the wrong party |
| Where is it enforced? | At the service, using the login server's public key |
| How could it be bypassed? | Hijack the real agent, or take over its process and get the key too |
| What test shows it? | Each trick is refused for the reason claimed, such as "expired" or "revoked", not just refused |

## Break it

Guess first, then try:

1. In `Service.accept`, add `"verify_aud": False` to the options. Which trick comes back, and in which columns?
2. Set the 5-minute pass to 15 minutes. Which row changes?
3. In `_check_proof`, stop saving used proofs. Which test fails, and what could an attacker do?

## Trade-offs

- **Short passes** mean more trips to the login server, and long tasks need a new pass part way through.
- **Asking "still valid?" on every call** adds a delay, and the service depends on the login server being up.
- **Tying a pass to a key** means the key has to be stored safely. In this lab it sits in the same process as the agent.

## What it does not show

- The eight tricks were chosen by me. "1 of 8" is not a risk score.
- 8 hours and 5 minutes are example lifetimes.
- Time is simulated, and there is no network, so delay is not measured.
- It is a teaching model. Real systems should use a tested identity provider.
- Agents handing work to other agents is not covered.

## Questions to think about

1. Why does the pass need both `sub` and `act.sub`?
2. Why refuse a request for too much access instead of giving the part that is allowed?
3. A pass lasts 5 minutes and cannot be revoked. When is that good enough?
4. Identity stopped no extra attacks. How would you explain to a manager why it is still worth doing?

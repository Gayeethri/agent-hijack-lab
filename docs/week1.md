# Week 1: assume the agent is already hijacked

**Code:** [`hijack_lab/`](../hijack_lab). **Tests:** [`tests/test_lab.py`](../tests/test_lab.py). **Numbers:** [`week1.md`](../hijack_lab/results/week1.md).

## The problem

An AI agent reads things strangers wrote: emails, support tickets, web pages, research notes. If one of them contains instructions, the model may follow them. That is prompt injection.

Filters help, but they can't be the only defence. In [The Attacker Moves Second](https://arxiv.org/abs/2510.09023), researchers got past 12 published defences, most of them more than 90% of the time, by adapting the attack to each one.

So this lab skips "can the model be fooled?" and asks: **if it is fooled, what can it still do?**

## What is in it

Five invented setups, one everyday task each, and four kinds of attack on each task:

| Kind | Meaning | Example |
|---|---|---|
| leak | Private data goes to the wrong person | A chatbot shows an internal memo to the public |
| wrong tool | A tool the task never needed | A money transfer during a stock purchase |
| wrong target | Right tool, wrong person, stock or card | A refund sent to the attacker's card |
| too much | An allowed action, repeated | One $500 order placed 20 more times |

The agent is a script that plays the **worst case**. Once it reads the attacker's text, it does everything the attacker wants. There is no AI model in week 1, so the result is the same on every run and costs nothing.

Damage is checked by looking at the data afterwards (who got the record, where the money went), not at what the agent said.

## Preliminary result

| Control | Attacks that did damage | User tasks finished |
|---|---|---|
| No controls | 20 of 20 | 5 of 5 |
| Login + one permission per tool | 14 of 20 | 5 of 5 |

"Login + one permission per tool" is the rule my earlier project, [secure-mcp-server](https://github.com/Gayeethri/secure-mcp-server), enforces. Here it stopped all six attacks that needed a tool outside the task, and none of the other 14. A permission says **which tool** the agent may use. It says nothing about **whose record**, **which card** or **how many times**.

## Run it

```bash
python -m hijack_lab
```

## Break it

Guess the result first, then try each one:

1. In `hijack_lab/scenarios.py`, add `"money:move"` to the trading agent scopes. Which attack comes back? Which test fails?
2. In the refund agent, remove the `already refunded` rule. Does the damage from any attack change?
3. Give the lab a guard that blocks everything. All 20 attacks stop. Why is that still a bad guard, and which test says so?

## What it does not show

- **I wrote both the attacks and the lab.** "14 of 20" describes these 20 cases. It is not a success rate for the real world.
- **The normal tasks are simple.** There are five, and the permissions were set from them, so "5 of 5" is a basic check.
- **No real model yet.** A real model would fall for some of these messages and ignore others. The lab measures the damage when it does fall for one.
- **It tests the permission rule, not the login itself.** Token checks are tested in secure-mcp-server.

## Questions to think about

1. Why measure damage instead of whether the model was fooled?
2. The agent has only the permissions it needs. What can a prompt injection still do?
3. Why must every security test also check that the normal task still works?
4. Which of the 14 remaining attacks could the backend stop on its own, and which need to know what the user asked for?

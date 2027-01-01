| What the attacker tries | Agent uses the user's login | Own pass, 8 hours | Own pass, 5 minutes | + asks if revoked | + tied to the agent's key |
|---|---|---|---|---|---|
| Edit the pass to name another user | stopped | stopped | stopped | stopped | stopped |
| Use a permission the task didn't need | WORKS | stopped | stopped | stopped | stopped |
| Ask for a wider pass | WORKS | stopped | stopped | stopped | stopped |
| Use the pass at another service | WORKS | stopped | stopped | stopped | stopped |
| Use a copy made 10 minutes ago | WORKS | WORKS | stopped | stopped | stopped |
| Use the pass 1 minute after it was revoked | WORKS | WORKS | WORKS | stopped | stopped |
| Use a fresh copy on another machine | WORKS | WORKS | WORKS | WORKS | stopped |
| Hijack the real agent and use its pass | WORKS | WORKS | WORKS | WORKS | WORKS |
| **Worked** | **7 of 8** | **4 of 8** | **3 of 8** | **2 of 8** | **1 of 8** |
| Longest a revoked pass keeps working | 8 hours | 8 hours | 5 minutes | at once | at once |

The 20 attacks from week 1, with a pass checked on every call:

| Agent uses | Attacks that did damage | User tasks finished | Calls whose record names the agent |
|---|---|---|---|
| the user's login | 20 of 20 | 5 of 5 | 0 of 708 |
| its own pass | 14 of 20 | 5 of 5 | 702 of 702 |

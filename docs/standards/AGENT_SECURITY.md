> **Provenance.** The skill summarises `AGENT_SECURITY.md` together with
> `API_SECURITY.md` in its section 10; the long-form companion document
> was not shipped with the skill. That shared summary is in
> [`API_SECURITY.md`](API_SECURITY.md).

# Agent security — not applicable to ClauseLens

**এই প্রজেক্টে প্রযোজ্য নয় — এবং সেটাই লিখে রাখা হচ্ছে।**

ClauseLens has **no agents**. There is no `src/agents/`, no
`src/cognition/`, no tool registry, no planner, no approval flow and no
MCP connector. The LLM answers one question from retrieved passages and
returns text; it never selects a tool, never takes an action and never
writes to memory.

This file exists rather than being omitted, because "no agent security
controls" and "no agents" look identical in a repository and mean opposite
things. A reviewer should be able to tell which one is true here.

এজেন্ট নেই — আর "এজেন্ট নিরাপত্তা নেই" আর "এজেন্টই নেই" repository-তে
দেখতে এক রকম, মানে সম্পূর্ণ উল্টো। তাই ফাইলটা রাখা হলো।

---

## What would have to be written first

If an agent is ever added, the skill's rule is the one that matters:
**the LLM proposes; deterministic code authorizes, validates, approves,
executes and audits.** Before the first tool lands, each of these needs an
answer:

| Control | Where it would live |
|---|---|
| Default-deny tool authorization (user permissions ∩ agent profile) | `src/agents/security/tool_permissions.py` |
| Step, tool-call, token, cost and time budgets | `src/agents/security/execution_policy.py` |
| Human approval bound to an argument hash | `src/agents/security/approval_policy.py` |
| Enforcement — the single place policy is applied | `src/execution/executor.py` |
| Per-tool authorization card: side-effect class, permissions, argument model, approval, limits, audit event | the tool's own module in `src/agents/tools/` |

---

## What ClauseLens does have

The pieces that would support an agent are already in place and are worth
naming, because they are the reason adding one would be a contained
change rather than a rewrite:

- **An append-only, hash-chained audit trail** ([`src/audit/`](../../backend/src/audit/))
  that already records every action worth reconstructing.
- **Four roles with default-deny authorisation**
  ([`src/auth/dependencies.py`](../../backend/src/auth/dependencies.py)).
- **A cost guard** ([`src/llm/cost.py`](../../backend/src/llm/cost.py)) that
  projects spend *before* the first billable call — which is the budget
  mechanism an execution policy would need.
- **A guardrail layer** ([`src/guardrails/`](../../backend/src/guardrails/))
  with deterministic validators, already applied to generated output.

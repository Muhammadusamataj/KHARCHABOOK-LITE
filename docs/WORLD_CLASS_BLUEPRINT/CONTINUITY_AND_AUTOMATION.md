# Persistent context and what 24/7 needs
A GitHub mission file makes OpenCode **restartable**, but does NOT keep a stopped agent running. 24/7 requires an active OpenCode process or supervised runner with GitHub permissions, power/network, budgets, one-writer locking and a safe scheduler.

## Every new execution session
- Fetch current repository and roadmap branch. Read goal, contract, ledger, phase JSON and last PROGRESS entries.
- Verify current main HEAD, releases, open PRs, owner decisions. Never execute stale instructions based on old fixed version.
- Claim first eligible TODO nano, one at a time; write IN_PROGRESS and branch/commit so another agent doesn't duplicate.
- Use J: isolated fixtures, execute, log exact evidence, update tracker JSON/CSV/PROGRESS and push GitHub commit.
- After each micro milestone, publish Roman Urdu done/failed/skipped/blockers and next task. On restart resume there.
- If external permission, accountant, production phone, data access or unfixable failure blocks a task, mark BLOCKED and continue ONLY truly independent safe tasks. Never silently mark PASS.

## Security of automation
No unattended production install; no unattended signing outside exact authorized release gates; no reading/copying keystores, accessing private books as tests or running real phone pairing without owner approval. User decides OS installer action. Avoid parallel writes to the same tracker branch.

## GitHub-based independent review
Reviewer can compare code diff, unit/Edge/device logs, exact SHA and task evidence via PRs; GitHub progress shows real recorded work, not an independently running agent. If tests weren't observed and artifacts aren't linked, report unverified. A CI validator may check ledger consistency, but cannot replace actual Windows Sandbox or Vivo verification.

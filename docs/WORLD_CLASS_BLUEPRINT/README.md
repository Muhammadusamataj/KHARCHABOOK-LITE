# KHARCHABOOK Lite World-Class Master Execution Roadmap
Created 2026-11-24. Authoritative target: a highly reliable, premium, Windows-authoritative accounting experience with an easy owner workflow and accountant-level data. **Docs-only plan, not a new release or completed engineering work.**

## Mandatory reading order for OpenCode
1. [Permanent <=3500-character mission](OPENCODE_GOAL_3500.md).
2. [Execution, safety and approvals](OPENCODE_EXECUTION_CONTRACT.md).
3. [Baseline snapshot](BASELINE_SNAPSHOT.md), [module map](FILE_MAP.md), [test/quality matrix](TEST_MATRIX.md), [risks and owner decisions](DECISIONS_AND_RISKS.md).
4. [Master nano-task tracker CSV](MASTER_TASK_TRACKER.csv), [phase machine JSON](PHASE_STATUS.json), [screen/state inventory CSV](SCREEN_INVENTORY.csv).
5. [Evidence/bug/decision templates](EVIDENCE_TEMPLATE.md), [GitHub continuity and automation](CONTINUITY_AND_AUTOMATION.md), [user-testing release train](INCREMENTAL_RELEASES.md).
6. [Real progress log](PROGRESS.md), [one-time starter prompt](OPENCODE_START_PROMPT.md).

## Each phase, complete micro and nano task
- [P00: Verified baseline, inventory, decisions and execution safety](P00_DETAIL.md) — 14 micro / 56 nano; Source-of-truth verify; safe reproducible initial state and autonomous resume.
- [P01: Financial safety, PR #74, Android sync and accountant readiness](P01_DETAIL.md) — 18 micro / 72 nano; Resolve finance integrity work and readiness while keeping owner/accountant external actions distinct.
- [P02: Exhaustive screen, task, accessibility and market UX audit](P02_DETAIL.md) — 18 micro / 72 nano; Measure all existing interactions and defects before choosing any redesign.
- [P03: Quiet Precision 2.0 full design system and reviewable prototypes](P03_DETAIL.md) — 18 micro / 72 nano; Specify every design token, component, state and screen; freeze only after owner approval.
- [P04: Minimal reversible Windows and Android UX implementation](P04_DETAIL.md) — 25 micro / 100 nano; Deliver owner-approved polish as small verified increments rather than one risky redesign.
- [P05: Independent QA, repeated signed releases, owner and accountant signoff](P05_DETAIL.md) — 19 micro / 76 nano; Repeat full QA for every increment; track real deployments, unknowns, external approvals and honest goal completion.

**Coverage: 112 uniquely identified micro milestones, 448 individually trackable nano actions.** Every nano has dependency, specific action, safety permission class, micro-acceptance criterion and intended evidence path. Initial state for all new roadmap actions is TODO. Existing shipped features are recorded in baseline context, not counted as newly completed Pxx steps.

## Repeatable agent loop
1. `git fetch` the docs branch and `main`; check exact signed public feed and owner approval.
2. Start `P00-M01-N01` or the first unblocked TODO with all required dependencies VERIFIED; do not redo validated tasks unless evidence/source changed.
3. Mark IN_PROGRESS with SHA; perform ONE isolated action with disposable fixtures; log command, exit, expected vs actual and test results.
4. Save an evidence file at CSV path (do not commit secrets/live records). Mark VERIFIED only with evidence; otherwise FAILED/BLOCKED_OWNER/BLOCKED_ENV.
5. Push scoped commit updating CSV, JSON and PROGRESS.md; after each micro record Roman Urdu summary/links and next ID.
6. Every approved release-sized increment uses [existing signed update mechanism](INCREMENTAL_RELEASES.md), complete test + rollback gates and owner-controlled installation.
7. Never claim continuous 24/7 work without an actual running agent. Repository files allow resumption, not invisible background execution.

### Recorded baseline, not a promise
Current tracker: Windows 2.7.11 signed seq 38; Android 1.0.10 build110 seq11; both published/device-verified. PR #74 open/tested (hold-lift vs older HOLD documentation conflict). Owner-run full Android bidirectional/retry checklist and independent real-books accountant signoff remain outstanding. Four V1 migration tests require genuine original V1 source. Verify anew every session.

### Product status versus task status
Task: TODO / IN_PROGRESS / VERIFIED / FAILED / BLOCKED_OWNER / BLOCKED_ENV. Product: IMPLEMENTED / TESTED / PACKAGED / RELEASED / DEVICE_VERIFIED / OWNER_CONFIRMED / ACCOUNTANT_SIGNED. Do not equate any of these without proof.

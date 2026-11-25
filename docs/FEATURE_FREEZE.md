# Feature freeze (owner decision, 2026-11-24)

**No new features until the owner lifts this freeze in writing.** The app already has more features than it has proven. The next weeks are for making what exists correct, clear and trusted.

## Allowed
- **Bug fixes**, especially wrong numbers, data loss and crashes, each with a regression test.
- **Fixes for verified UI/UX problems** (the P1 items in the Codex P02 audit, PR #92), done inside the existing screens and style.
- **Tests, evidence, docs**, and releases of the above under the runbook and standing approval.
- **Read-only audits** (UI/UX, accounting, security).

## Not allowed
- New modules, screens, reports, settings or workflows, and new options on existing forms. The only exception is something the owner explicitly approves for a fix: the payroll "also add to register" option is approved, see below.
- Redesigns. Quiet Precision 2.0 stays a prototype until the freeze ends and the owner approves it, using real phone tests and new-user feedback.
- Starting P03/P04 production UI work, tax, multi-currency, purchase orders, stock valuation, user roles.

## Owner-approved exception (2026-11-25)

- Optional per-entry expense `note` is approved by the owner in chat: "hn main chahata hu", scope "App + search (Recommended)". It is the **only** active exception to this freeze. Allowed scope: add/edit expense form, Entry Preview, Change History, register search, backup/merge preservation and Windows↔phone sync. Excel/PDF layouts stay unchanged. This exception does **not** authorize a release, installer or live-data change.

## Who is doing what (updated 2026-11-25)
- **Done by Claude and released:**
  - accounting audit fixes and payroll→register (2.7.12),
  - Windows UX fixes (2.7.12, 2.7.13),
  - Android receipt viewer (1.0.11),
  - roadmap closeout (414/448 VERIFIED).
- **Owner next:** see "Goal status — 2026-11-25" in `docs/MASTER_GOAL.md` (phone checklist, daily use feedback, accountant review).
- **OpenCode/Codex** (if used again): fix only what the owner reports, as small reviewed PRs under this freeze. Rerun the accounting audit scripts and the full runbook gates before any release.

## Order of work
1. Accounting audit fixes (Claude).
2. P1 UX fixes (Codex, reviewed by OpenCode).
3. The owner's phone checklist and 2–3 new-user tests.
4. Only then decide, with the owner, whether to lift the freeze.

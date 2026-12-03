# KharchaBook Lite — AI Collaboration Contract

**First, every time (owner rule, 2026-12-02):** read `docs/WORK_LOCKS.md`. Claim your area with `python tools/checks/work_lock.py claim ...` before changing anything, never work in another agent's folder, and run `python tools/checks/check_all.py` (`--full` before a release) before any merge.

**Start here, regardless of which AI assistant or coding agent is used.** This repository is the portable, authoritative handoff for KharchaBook Lite. Read `docs/AI_PROJECT_CONTEXT.md`, `docs/WORKFLOWS_AND_ACCEPTANCE.md`, `docs/CODE_MAP_AND_TESTS.md`, and `docs/RELEASE_CONTRACT.md` before proposing changes. Check `docs/CURRENT_STATUS.md` and `CHANGELOG.md` for the current version. Do not assume the conversation history will be available.

## The product in one paragraph
KharchaBook Lite is a **private, offline-first Windows expense register** built to replace the owner's daily construction Plot/project and General/Home Excel bookkeeping workflow, **not** to replicate Microsoft Excel or grow into an ERP. It also offers optional same-Wi-Fi phone access, receipt photo/PDF attachments, professional PDF statements, original-format Excel import/export, backups and signed installer updates. The owner is a non-developer; favor reliable, fast, familiar workflows and Roman Urdu explanations over new modules. Keep it separate from the unrelated **Construction Brain** project.

## Current direction and where to start (2026-11-20)
The owner now wants QuickBooks-like accounting coverage that stays easy for a non-accountant (see the repository-root `docs/MASTER_GOAL.md`). Before any work, read the repository-root `docs/TRACKER.md` (task status: update it after every step) and, for any release, follow the repository-root `docs/RELEASE_RUNBOOK.md` exactly.

## FEATURE FREEZE (owner, 2026-11-24)
**No new features.** Only bug fixes, verified UI/UX fixes inside existing screens, tests and docs. Read the repository-root `docs/FEATURE_FREEZE.md` before any work: it lists what is allowed, who is fixing what, and which files are reserved.

## Non-negotiable rules
0. **Don't break what already works.** New work must not break the existing UI/UX or any feature that is already built: no redesign, no moved, renamed or removed controls, no changed behaviour of existing features. Add new things beside them in the existing style. Every test that passed before must still pass.
1. **Audit the existing code first.** Different AIs have repeatedly proposed already-built features. Confirm presence/absence by looking at code and tests; cite the relevant module/function in reports. No speculative rewrites.
2. **Do not change user data without explicit approval.** Work on isolated test databases. Never rewrite existing amounts, quantities, dates, voucher numbers, descriptions or attachments; do not remove suspected demo/test expenses on your own.
3. **Financial correctness over cosmetics.** Preserve debit/credit adjustment signs, true running balances, period brought-forward and closing amounts, and the *unchanged original full-register Excel layouts*. Never sum cumulative running-balance cells as spending.
4. **Quantity integrity.** Units are optional but meaningful; never add bags and tons together. Historical `Qty=1` with no rate/unit is **ambiguous**: never invent a quantity or silently migrate it. Existing v2.4 UI labels such entries unverified.
5. **Voucher number is a physical-document reference.** The owner writes V# on physical invoices and files them in numerical order. Never silently renumber. Several lines may deliberately share one V#; attached scans stay linked to their original expense.
6. **Preserve everyday speed.** Quick Entry, 3-at-once/multi-line entry where supported, Save & New, description suggestions/autocomplete, quantity/rate entry, shortcut keys, and inline edit already exist. Avoid creating redundant features or extra dialogs.
7. **Read-only analysis.** Selection, search, filtered totals, summaries and export must not change transaction records. Distinguish filtered totals from manually selected totals. Search is not fuzzy by default: `gera, gaira` is an **explicit OR** search, not silent equivalence.
8. **Preserve offline architecture and privacy.** SQLite data stays local; phone access is passcode-protected on trusted private Wi-Fi only, over HTTP; no public internet exposure, online account, AI cloud or live multi-PC sync. Exception (owner, 2026-12-04): the AI guide may use the owner's own AI server (Ollama) on this PC, the private network or their Tailscale network (`ai_server.py`): every resolved address must be private/Tailscale, checked before each answer; no proxy or redirects; only the typed question and the built-in help note are sent, never entries, amounts or names.
9. **Preserve safety and compatibility.** Attachments, `.kbackup` backup/verify/restore/merge, local and folder/HTTPS signed updates, pre-update safety copies and rollback must not regress. Update signing key is external and must never be included or committed. Do not forge/publish an update without valid signing access.
10. **Scope discipline.** Fix confirmed bugs and changes with direct user benefit. Do not add supplier ERP, payroll, inventory, formula grids, pivot designers, enterprise cloud or dashboards unless separately requested and approved.
11. **Evidence, not confidence.** Distinguish source inspection, unit tests, browser/Wine tests, and actual physical Windows/phone testing. Do not claim a test passed unless run or directly evidenced by a current log. If a dependency, key, old workbook or live hardware is unavailable, say so.
12. **Do not release without approval.** For planning tasks, report plan and stop. For approved implementation tasks, test, document changes, then follow `docs/RELEASE_CONTRACT.md`.

## How to approach a new task
- Read `docs/CURRENT_STATUS.md`, the task request, then inspect affected files and run relevant baseline tests.
- **Research before building each feature (owner instruction, 2026-12-01).** Compare existing KharchaBook behavior with relevant real-world products and primary sources. Identify which workflows save the owner time, where they fail on local data or terminology, and which ideas fit offline use. Define an acceptance check with a realistic example before coding.
- Explain the existing implementation, concrete gap, minimal patch, risks, and precise acceptance checks. Ask approval only for significant new functionality, destructive changes, schema migrations or changed accounting semantics.
- Implement minimal diffs with regression tests in the existing structure. Update `CHANGELOG.md` and `docs/CURRENT_STATUS.md` only when the release/state genuinely changes.
- Supply the agreed **three release artifacts** only when a release is explicitly requested: Windows Installer `.exe`, complete Source `.zip`, and Signed Update Files `.zip`. No separate preview HTML or report files; summarize in chat. Never assume Google Drive upload is necessary: the owner normally updates from a locally extracted signed folder.
- End your session with a succinct handoff using `docs/AI_HANDOFF_TEMPLATE.md` so another AI can continue without retelling the whole story.

## Sources and conflict resolution
Latest explicit owner instructions > verified current source code and tests > up-to-date versioned docs > older audits/chat prompts. Research reports are **hypotheses until checked**. Do not assume a planned feature exists until confirmed in code.

## Active master quality cycle

The owner's latest consolidated instruction authorizes six sequential phases on `quality/master`, starting with P0 financial/import/date integrity. `docs/QUALITY_TRACKER.md` is the single active issue tracker. Historical trackers are evidence only. The separate `feature/print-bills` stays frozen; preserve its existing implementation for phase 4. Bulk Delete and Project File are approved in phases 3/5; Android/offline sync/Tailscale remain excluded. Use disposable databases, verify each phase and record blockers honestly; do not stop safe authorized work merely because genuine legacy fixtures, physical devices or release signing are unavailable. Publishing/security-sensitive release actions still require their documented gates.

## Android companion (approved 2026-11-12)

The owner approved a KharchaBook Lite Android app with offline entry and LAN sync. This overrides the earlier "Android/offline sync excluded" notes for the `feature/android-sync` branch only. Cloud services, relay/internet sync and background sync remain excluded. Exception (owner, 2026-12-03, Windows 2.8.4): Tailscale away-from-home sync exactly as in `docs/TAILSCALE_SYNC_DESIGN.md`: an owner switch (off by default, computer-only `/api/lan/tailscale/enable|disable`) starts a third, sync-only listener inside app.py on the tailnet IPv4 address confirmed by `tailscale.exe ip -4`, on the phone-access port. It serves only `POST /api/sync` (everything else 404, Host must be the literal IP, PIN refused), answers `503 tailscale_off` when the switch is off, and the pairing code gets `p[5]` only while it runs. No second process, no `setup()`, no environment override, no change to sync.py, lan.py or phone_access.py; tests fake the address through `app.tailnet_ip` on 127.0.0.2 (`tests/test_tailscale_sync.py`). Rules: the PC stays authoritative; the phone adds entries; it edits only its own entries (`edit`), or register entries (`edit_register`) while Windows Phone Access allows register edits for that phone; receipts only on entries this phone created, or entries it has an accepted edit/edit_register on (enforced in `sync.py` `_edit`, `_assign` and `_receive_blob`); it never deletes PC data; no separate phone voucher series; nothing is renumbered; do not start the Android emulator. Read `sync.py` and the 2.6.0 section of `docs/QUALITY_TRACKER.md` before touching sync.

## Current handoff

The owner reports running 2.5.1. The Project File maintenance candidate is 2.5.2/schema 5. Read `docs/CURRENT_STATUS.md`, `docs/MASTER_QUALITY_HANDOFF.md` and `docs/QUALITY_TRACKER.md` for Windows build, disposable upgrade evidence and remaining gates. Preserve the frozen Print Bills branch, `updates.py`, `packaging/release_tool.py` and the trusted key. Use only the existing authorized signing environment.

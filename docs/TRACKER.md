# KharchaBook work tracker

**Agents: read this first and update it after every completed step** (same commit as the work). Keep entries short: what changed, where, test result. Never mark something done without test evidence.

Status words: `todo` · `doing` · `done (tested)` · `released` · `owner-confirmed`. Keep "tested", "released" and "owner-confirmed" separate.

**Owner's standing rules:**
1. Don't break the existing UI/UX or any feature that is already built. See `docs/RELEASE_RUNBOOK.md` → Rule zero.
2. The owner makes simple entries. The app builds the accounting automatically and only asks, in plain words, when something is truly needed. The full accountant detail stays available for professionals.
3. Never touch live data (`I:/KharchaBook_Data`, the installed app in `I:\KharchaBook Lite`). Use disposable data only.
4. Releases follow `docs/RELEASE_RUNBOOK.md`, with the owner's yes before publishing.

## Current state

- **Live Windows release:** 2.7.1, sequence 28, data format 12. The owner was on 2.7.0 on 2026-11-20 and updates through Settings.
- **Android:** 1.0.9, unchanged. Android work is owned by Kiro; coordinate before touching it.
- **`main`:** contains 2.7.1 (PRs #31, #32, #33).

## Tasks

| # | Task | Status | Notes / evidence |
|---|---|---|---|
| 1 | Accounting foundation (COA, ledgers, journals, invoices, credits, cash/bank, bank recon, TB, P&L, BS, project report, corrections) | released 2.7.0 | `docs/ACCOUNTING_GAP_ANALYSIS.md` |
| 2 | Easy accounting phase 1 (Summary, one-click categories, TB with register entries, paid-from cash/bank, Overview reminder, tab help) | released 2.7.1 | `windows/docs/ux-evidence/windows-easy-accounting/` |
| 3 | Backup **Merge** copies paid-from choices (`expense_paid_from:*`, `register_paid_from:*`), with tests | todo | Replace already keeps them. Merge must map incoming entry and register IDs the same way the supplier details are merged in `backup.py`. |
| 4 | `docs/QUICKBOOKS_GAP_LIST.md`: each QuickBooks area marked exists / partial / missing, with evidence and a suggested order | todo | Candidates are in `docs/OPENCODE_GOAL.md` Phase 2. Build nothing from it until the owner picks. |
| 5 | Optional polish: tooltips on accounting column headers | todo | Low priority |
| 6 | Real-phone sync check with 2.7.x | todo (owner) | Owner syncs once from the phone and confirms. |

## Log (newest first)

- 2026-11-20: Release runbook, Sandbox harness (`windows/packaging/sandbox`, `prepare_sandbox.py`) and the public-release checker (`verify_public_release.py`) added. Both scripts were checked against the real 2.7.0 → 2.7.1 upgrade.
- 2026-11-20: 2.7.1 released (sequence 28). Sandbox upgrade over 2.7.0 PASS, public download verified.
- 2026-11-19/20: 2.7.0 released (sequence 27). Sandbox upgrade over 2.6.13 PASS. The owner updated and approved the category mappings; totals reconcile.

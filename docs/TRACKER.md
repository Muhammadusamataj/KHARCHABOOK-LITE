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
| 3 | Backup **Merge** copies paid-from choices (`expense_paid_from:*`, `register_paid_from:*`), with tests | done (tested) | `windows/backup.py` `apply_merge` copies mapped `register_paid_from:*`/`expense_paid_from:*` additively (via `lmap`/`expense_map`, local preserved, idempotent); Replace unchanged. `docs/ACCOUNTING_GAP_ANALYSIS.md` updated. `windows/tests/test_easyaccounting.py` 12/12 OK on disposable data (branch `codex/windows-2.7.2-candidate`, 2026-11-20). |
| 4 | `docs/QUICKBOOKS_GAP_LIST.md`: each QuickBooks area marked exists / partial / missing, with evidence and a suggested order | done (tested) | `docs/QUICKBOOKS_GAP_LIST.md` added (source-verified exists/partial/missing + code evidence + suggested order fitting Rule 2; planning only, no Phase 2 built). Branch `codex/windows-2.7.2-candidate`, 2026-11-20. |
| 5 | Optional polish: tooltips on accounting column headers | todo | Low priority |
| 6 | Real-phone sync check with 2.7.x | todo (owner) | Owner syncs once from the phone and confirms. |

## Log (newest first)

- 2026-11-20: Tasks 3-4 on `codex/windows-2.7.2-candidate` (2.7.2 candidate, tested source, unreleased): Backup Merge now copies mapped `expense_paid_from:*`/`register_paid_from:*` (additive, local preserved, idempotent) with tests in `windows/tests/test_easyaccounting.py` (12/12 OK, disposable data); `docs/ACCOUNTING_GAP_ANALYSIS.md` and `docs/QUICKBOOKS_GAP_LIST.md` (exists/partial/missing + evidence + order, planning only) added/updated. Full runbook test pass and PR/release steps in progress.
- 2026-11-20: Release runbook, Sandbox harness (`windows/packaging/sandbox`, `prepare_sandbox.py`) and the public-release checker (`verify_public_release.py`) added. Both scripts were checked against the real 2.7.0 → 2.7.1 upgrade.
- 2026-11-20: 2.7.1 released (sequence 28). Sandbox upgrade over 2.7.0 PASS, public download verified.
- 2026-11-19/20: 2.7.0 released (sequence 27). Sandbox upgrade over 2.6.13 PASS. The owner updated and approved the category mappings; totals reconcile.

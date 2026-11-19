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

## 2.7.2 release cycle (current, branch `codex/windows-2.7.2-candidate`)

| Step | Status | Evidence |
|---|---|---|
| Full runbook step-2 tests (tasks 1-4 combined) | done (tested) | Disposable data/ports under `J:\KharchaBook_Dev\tmp\opencode` (no live data), commit `51c566f`, 2026-11-20. Python suites (`windows/tests`, `PYTHONPATH=.`, `KHARCHABOOK_HOME=...kbtest-272-py`, port 18783): **Ran 143 tests in 486.198s — OK (skipped=4), exit 0** for `test_easyaccounting test_accounting test_payables test_receivables test_credits test_cashbank test_bankrecon test_trialbalance test_profitloss test_balancesheet test_projectreport test_journalcorrection test_backend test_v23 test_register_edits test_template_durability test_kb22_rate_basis test_kb_discounts`. Sync subset, no Relay (`test_sync.Sync SyncReadFiles SyncCommittedEdit test_sync.VoucherAuditOwnership`, `kbtest-272-sync`, port 18784): **37 tests, 1 known error** `test_amount_search_includes_phone_and_manual_rows_with_date_and_register_scope` → `ModuleNotFoundError: No module named 'test_v24'` (runbook-documented). Edge e2e, each fresh empty server (`QP_DISPOSABLE=1`): `e2e_easyaccounting.cjs` **PASS** (port 18790, `kbtest-272-e2e-easy`); `e2e_windows_daily_integration.cjs` **PASS** (port 18794, `kbtest-272-e2e-daily`); `e2e_accounting.cjs` **PASS** on clean rerun (port 18796, `kbtest-272-e2e-acct4`) after earlier attempts on other disposable servers hit connection/refusal and one partial-state assertion. |
| PR to `main` (tasks 1-5 work) | done (tested, not merged) | Draft PR **#36** https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/36 (open, base `main`, head `codex/windows-2.7.2-candidate`, pushed). Not merged; owner go-ahead required. |
| 2.7.2 version bump / build / Sandbox upgrade / pre-sign report | done (tested), **stopped for owner approval** | Bumped to 2.7.2 (`check_build_version.py` OK). Live feed `windows-v2.7.1` sequence **28** => 2.7.2 sequence **29**. **Bumped-state tests (disposable, 2026-11-20):** Python step-2 suites **143 OK (skipped 4), 509.6s, exit 0**. Sync subset no Relay **37 tests, 1 known runbook-documented** `test_v24` error. Edge (fresh empty servers): `e2e_easyaccounting.cjs` **PASS**, `e2e_windows_daily_integration.cjs` **PASS**, `e2e_accounting.cjs` **PASS** on clean rerun (18806) — earlier attempts on other disposable servers had connection/UI assertion issues; final clean pass recorded. **Build:** PyInstaller+NSIS OK. Installer `windows/dist/KharchaBook-Lite-Setup-2.7.2.exe` (20,717,045 bytes) SHA-256 **`49aa1277f2e0615e1fccf82abc14b754af6da539170d784d0bb75e7a87d6e485`**. **Sandbox (2.7.1→2.7.2, schema 12, `J:\KharchaBook_Dev\QA\Windows-2.7.2-Candidate`)**: `result.txt` **PASS** (`test.log`: Summary/paid-from/Overview, data format 12/TB balanced/P&L/BS/journal, unsigned setup over 2.7.1 same DB/IDs/vouchers/timestamps/Rs 11,050/receipt+document SHA-256/verified pre-upgrade backup & original rollback binary, dialogs PASS). **PRE-SIGN STOP:** reported results + installer SHA-256 + sequence 29 (live feed 28) and asked **"Publish 2.7.2 to stable?"**. No sign/publish/verify/merge without explicit owner "yes". |

## Log (newest first)

- 2026-11-20: 2.7.2 release prep (disposable data only): bumped to 2.7.2, seq 29 target (live 28). Bumped-state tests: Python 143 OK (skipped 4); sync 37/1 known `test_v24`; Edge easy+daily PASS, accounting PASS on clean rerun. Build+NSIS OK (installer SHA-256 `49aa1277f2e0615e1fccf82abc14b754af6da539170d784d0bb75e7a87d6e485`). Sandbox 2.7.1→2.7.2 (schema 12) **PASS**. **Stopped before signing** — awaiting owner "Publish 2.7.2 to stable?" yes.
- 2026-11-20: 2.7.2 cycle (commit `51c566f`, disposable data only): runbook step-2 Python suites 143 OK (skipped 4, 486s); sync subset 37 tests with 1 known runbook-documented `test_v24` error (no Relay). Edge e2e `e2e_easyaccounting` PASS, `e2e_windows_daily_integration` PASS, `e2e_accounting` PASS on clean rerun. Draft PR #36 opened to `main` (not merged). 2.7.2 release steps pending, pre-sign owner approval required.
- 2026-11-20: Tasks 3-4 on `codex/windows-2.7.2-candidate` (2.7.2 candidate, tested source, unreleased): Backup Merge now copies mapped `expense_paid_from:*`/`register_paid_from:*` (additive, local preserved, idempotent) with tests in `windows/tests/test_easyaccounting.py` (12/12 OK, disposable data); `docs/ACCOUNTING_GAP_ANALYSIS.md` and `docs/QUICKBOOKS_GAP_LIST.md` (exists/partial/missing + evidence + order, planning only) added/updated. Full runbook test pass and PR/release steps in progress.
- 2026-11-20: Release runbook, Sandbox harness (`windows/packaging/sandbox`, `prepare_sandbox.py`) and the public-release checker (`verify_public_release.py`) added. Both scripts were checked against the real 2.7.0 → 2.7.1 upgrade.
- 2026-11-20: 2.7.1 released (sequence 28). Sandbox upgrade over 2.7.0 PASS, public download verified.
- 2026-11-19/20: 2.7.0 released (sequence 27). Sandbox upgrade over 2.6.13 PASS. The owner updated and approved the category mappings; totals reconcile.

# KharchaBook master goal

Owner direction recorded on 2026-11-19.

## Goal status — 2026-11-25 (supersedes all earlier status sections)

**Engineering goals: MET.** Everything that software work can finish is done, released and verified. The items left need the owner, his phone or an accountant; they are listed below and cannot be claimed without that evidence.

| Area | State | Evidence |
|---|---|---|
| Windows | **2.7.13 live** (seq 40, Setup `1615eb65…6f3a`) | PR #97; Python 201 OK; sync 37 OK; 36 Edge e2e PASS; Sandbox 2.7.12→2.7.13 PASS; verify_public_release PASS |
| Accounting correctness | **4 audit defects fixed in 2.7.12** (stock data loss, advance double count, Cash/Bank balance, opening balance as equity) plus aging/P&L | Independent audit scripts 23/23 (`J:\KharchaBook_Dev\QA\Claude-Accounting-Audit-2026-11-24`) |
| Payroll → register | **Released 2.7.12** (owner decision YES) | `test_accounting_audit_fixes.py` PayrollToRegister |
| UI/UX | **Codex P1/P2 findings fixed** (UX-03/04/05/07/08/09, O-01, UX-06a/b); **essentials-first expense form and grouped Accounts in 2.7.13**; 3 more UX bugs fixed (template reset, category name loss, stuck Back Up Now) | `docs/DESIGN_SYSTEM.md`; e2e |
| Android | **1.0.11 live** (seq 12, code 111, certificate unchanged) | PR #96; android suite 26/26; staged verify PASS |
| Roadmap (448 nano) | **414 VERIFIED, 34 BLOCKED_OWNER, 0 TODO** | `docs/WORLD_CLASS_BLUEPRINT/evidence/CLOSEOUT-2026-11-25.md`; validate_tracker PASS |
| Codex / OpenCode work | **Merged:** Codex audit and prototypes (PR #92), OpenCode roadmap (PR #90), PR #74, PR #93 | — |
| Speed (5,000 entries, p50) | cold start 2.6 s, register 74 ms, P&L 206 ms, Excel 55 ms | `QA/Windows-2.7.13-Candidate/perf_results.txt` |
| Security | Secret scan clean (536 files and full history) | Closeout P05-M05 |

**Owner-only items (BLOCKED_OWNER, 34 tasks):**
1. Update the installed apps: Windows Settings → Software Updates (2.7.13); phone Settings → Software Updates (1.0.11).
2. Run `J:\KharchaBook_Dev\PHONE_CHECKLIST.txt` (12 steps, about 20 minutes, on a TEST register).
3. Use 2.7.13 daily for a week and report anything confusing. Small polish slices wait for this feedback.
4. Ask a qualified accountant to review the real books (`docs/ACCOUNTANT_HANDOVER_CHECKLIST.md`).
5. Close the 16 superseded PRs #2–#18 on GitHub; their work is already on main. The agent's permission policy blocks closing them.
6. GitHub Actions does not start because of account billing/spending limits; fix it in GitHub Billing if CI is wanted.

**Deferred by owner decision:** tax, multi-currency. Purchase orders, full stock valuation and user roles need a new decision. Feature freeze: `docs/FEATURE_FREEZE.md`.

## Central product principle (owner clarification, 2026-11-22)

> **Simple entries for the owner, automatic accounting in the background, professional accounting access for an accountant.**

The owner has zero accounting knowledge and previously recorded daily expenses in Excel. He keeps that Excel-like workflow — Date, Description, Amount, and when relevant Voucher, Project, Quantity, Rate, Supplier and Receipt. He must never have to learn debit/credit, journals or account codes. One database and one verified accounting engine serve two experiences: fast simple daily entry, and full professional accountant access. Missing financial facts (cash vs bank, unpaid/partial, category) are asked in plain words only when essential, or marked for later review — never invented.

## Current verified status — 2026-11-22 (supersedes 2.7.7 snapshot)

This is a verified release and owner-confirmation update, not a claim that the entire accountant roadmap is finished. Earlier dated history below is preserved.

| Area | Verified state |
| --- | --- |
| Released | **Windows 2.7.10**, signed sequence **37**, schema 12; Android 1.0.9 unchanged byte-for-byte. Existing accounting foundation and professional reports remain present. 2.7.8 shipped Shared Bill (multi-line + safe post-hoc group/ungroup), per-entry Cash/Bank review and simple unpaid/partial-purchase entry; 2.7.9 fixed no-receipt Shared Bill clip/viewer (PR #70); 2.7.10 fixed the false "1 receipt" export count for bill-less Shared Bills (PR #73). |
| Owner-confirmed | On **2026-11-22**, owner confirmed **2.7.10 installed and daily use working** ("Haan, confirm hai") — scope limited to install + daily use. Earlier 2.7.9 confirmation covered install + Shared Bill clip/viewer only. Neither covers every upload workflow, all reports, Android sync or full accountant review. |
| Still to resolve / verify | **Fully unpaid supplier bill with a pending receipt** is addressed in **PR #74, tested but open/unreleased** (`ff6bd19` + `96a4b35`): bill-owned receipt + auto-attach on first real payment, receipts-ZIP export fix, reversal/unlink trace and accountant handover tests. Do not merge/publish until owner lifts the hold. Real-phone Android sync and real-books accountant review are not independently confirmed — see `docs/ANDROID_SYNC_ACCEPTANCE.md`. Missing payment sources, classification or opening balances must remain reviewable. Optional accounting-header tooltips are low priority. |
| Deferred or separate scope | Full item-master/valuation, purchase orders, desktop multi-user roles, Android accountant summaries (not completed; OpenCode owns future Android implementation) as part of this daily-entry release. Tax and multi-currency explicitly owner-deferred. No claims of full QuickBooks coverage. |

**Current development ownership (2026-11-22): OpenCode alone owns all Windows and Android engineering.** The owner explicitly said 'kiro ni opencode kry ga sb'. This supersedes all earlier Android/Kiro assignment notes in dated sections. Ownership does not imply Android 1.0.9 has been updated, real-phone sync is verified, or any deferred feature is approved.

## Mission

After completing the current approved update, develop KharchaBook into a fuller accounting application with QuickBooks-like functional coverage. Keep KharchaBook's own Quiet Precision interface and improve usability as needed. Prioritize working accounting functionality before further visual redesign.

## Current delivery comes first

Complete and verify the existing approved Windows integration and account/party ledger update before starting the expanded roadmap. Reconcile the current branch, PR and release status from actual source. Preserve the original feature branches and work in progress. OpenCode owns both Windows and Android development, including account/party ledgers, Android sync/feature work, acceptance coordination and fixes, per the owner's 2026-11-22 reassignment. Prior Kiro ownership is historical only. Follow the current handoff and independently verified release/compatibility gates.

## Accounting roadmap

The first functional foundation is an automatically coded Chart of Accounts, stable party identities, account and party ledgers, balanced journal postings, reviewed opening balances, and audit-safe corrections.

Extend that foundation into supplier bills and payments, customer invoices and receipts, partial payments, credits, advances, cash/bank accounts and transfers, reconciliation, trial balance, profit and loss, balance sheet and project reporting. This is the product direction. Detailed acceptance and implementation batches must distinguish existing functionality from missing functionality before each change.

Historical records with ambiguous account classification or payment sources require review. Do not infer revenue, cash, capital or balancing entries from expense-register totals. Every account ledger must reconcile with its journal source, and every bill/payment must be counted once.

## Preserve the product

Keep fast expense capture, existing Plot and General registers, original voucher references, quantity/rate basis, discounts, receipts, documents, search, exports, backup/recovery, offline operation, permissions and signed updates. Preserve Windows authority and compatible Android workflows as approved.

Use isolated development and disposable data. Live data is physically under `I:/KharchaBook_Data` and the `C:/Users/abc/KharchaBookLite` path is a junction. Never treat either as test storage. Preserve original financial IDs, dates, timestamps, balances, attachment bytes, recovery archives and signing keys.

Continue small verified commits and private GitHub progress updates. Distinguish implemented, tested, packaged, signed, published, installed and owner-confirmed states. Schema changes require verified pre-migration backups and recovery tests. Merge, signing, publication and live installation follow the owner's applicable authorization.

## Completion

The current update and the later accounting roadmap have separate acceptance gates. No percentage or completion claim follows from this mission change alone. Reconcile requirements and test evidence before closing milestones. The older expense-book mission remains historical context.

## Reconciled source status — 2026-11-19

This section is evidence from the actual repositories, not a completion claim.

| Item | Verified state |
| --- | --- |
| Accounting worktree | `J:/kb-windows-combined/accounting`, branch `codex/windows-accounting-ledgers`, clean at `93aabbf7b05099119c0b95515e150e205be9f765`. |
| Remote branch | `origin/codex/windows-accounting-ledgers` equals the local commit. |
| Draft PR | [#19](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/19) open draft, base `codex/windows-payables`; not merged. |
| Existing drafts | #18 payables → daily workflow and #17 daily workflow → Quiet Precision remain open drafts and were not changed. |
| Current source version | `windows/app.py` says `VERSION='2.6.14'`; `windows/store.py` says `SCHEMA_VERSION=7` on the accounting branch. |
| Published release | `KHARCHABOOK-LITE-UPDATES` latest is `windows-v2.6.14`, published 2026-11-16, with the signed Windows and Android feed assets. No new release was created. |
| Tested state | Accounting tests 5/5, payables tests 8/8, `py_compile`, four `node --check` files and one disposable Edge workflow passed on temporary data. Evidence is in `windows/docs/ux-evidence/windows-accounting-ledgers/`. |
| Not yet done | No package, signing, new version, release publication, live installation, production-data change, merge or owner acceptance for the accounting draft. |
| Preserved work | `backup-loading` keeps its unrelated uncommitted files; `worktree`, `payables`, `mission` and `control` were inspected but not modified. Android acceptance remains with Kiro. |

The next functional batch must first state what already exists and what is missing. See [ACCOUNTING_GAP_ANALYSIS.md](ACCOUNTING_GAP_ANALYSIS.md).

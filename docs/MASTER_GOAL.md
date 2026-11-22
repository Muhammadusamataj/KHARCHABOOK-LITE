# KharchaBook master goal

Owner direction recorded on 2026-11-19.

## Central product principle (owner clarification, 2026-11-22)

> **Simple entries for the owner, automatic accounting in the background, professional accounting access for an accountant.**

The owner has zero accounting knowledge and previously recorded daily expenses in Excel. He keeps that Excel-like workflow — Date, Description, Amount, and when relevant Voucher, Project, Quantity, Rate, Supplier and Receipt. He must never have to learn debit/credit, journals or account codes. One database and one verified accounting engine serve two experiences: fast simple daily entry, and full professional accountant access. Missing financial facts (cash vs bank, unpaid/partial, category) are asked in plain words only when essential, or marked for later review — never invented.

## Current verified status (reconciled 2026-11-22 from source, branches, merged PRs and release records)

This is a documentation reconciliation, not a completion claim. Dated sections below remain as history; this section supersedes their older "current" wording.

| Category | Verified state (evidence) |
| --- | --- |
| Already implemented and released | Windows **2.7.7** is live (signed seq 34, data format 12; `windows/app.py` `VERSION='2.7.7'`, `windows/store.py` `SCHEMA_VERSION=12`, merged PR #52). Released line: accounting foundation 2.7.0; easy accounting + paid-from 2.7.1; Backup **Merge** copies paid-from 2.7.2; budget-vs-actual, aging/statements, bank-import 2.7.3; speed/N+1 2.7.4; recurring entries, estimates→invoices, audit-log view 2.7.5 (merged PRs #43/#44/#45); stock-count inventory 2.7.6 (#49); simple payroll 2.7.7 (#52). Android 1.0.9 unchanged. |
| Implemented but not released | None confirmed on the verified `main` line: every feature merged from PR #31 onward is in a published release. Older "unreleased" labels for F4/F5/F6 in `PROGRESS.md` and `docs/TRACKER.md` are stale and are reconciled here and there. |
| Partially implemented | **Shared Bill** (multiple items under one physical receipt + safe grouping of previously saved entries): implemented locally but uncommitted on `J:/kb-shared-bill`, branch `feature/shared-bill`, owned by another agent. Not committed, pushed, PR'd, merged, release-gated or released. Do not duplicate or rebuild it. |
| Missing | Optional tooltips on accounting column headers. Real-phone sync confirmation with 2.7.x (owner action). Per-entry "paid from" review is no longer missing: implemented on reviewed draft PR #61 (`opencode/windows-paid-from-review`), not merged or released — released 2.7.7 still shows only a count. |
| Newly approved requirements (2026-11-22, not yet built) | The central principle above as the binding product goal; explicit support for Cash / different Bank accounts / partly paid / unpaid (udhaar) / unknown payment source without inventing facts; one shared bill across multiple items plus grouping of existing entries while retaining original IDs, quantities, categories, vouchers and history. These are requirements, not completed work. |

## Mission

After completing the current approved update, develop KharchaBook into a fuller accounting application with QuickBooks-like functional coverage. Keep KharchaBook's own Quiet Precision interface and improve usability as needed. Prioritize working accounting functionality before further visual redesign.

## Current delivery comes first

Complete and verify the existing approved Windows integration and account/party ledger update before starting the expanded roadmap. Reconcile the current branch, PR and release status from actual source. Preserve the original feature branches and work in progress. OpenCode is handling account/party ledger development and Kiro owns Android acceptance and Android-specific fixes. Coordinate through the handoff before touching their work.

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

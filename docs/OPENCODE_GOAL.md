# OpenCode goal: make KharchaBook accounting usable for a non-accountant owner

Written 2026-11-20. Owner direction: KharchaBook should grow into a fuller accounting app (QuickBooks-like coverage), but the owner is **not an accountant**. The accounting released in Windows 2.7.0 works and reconciles, but it is hard for the owner to read and check. This goal comes first. QuickBooks-style new modules come after it (Phase 2).

## Reconciled status — 2026-11-22 (supersedes the dated 2026-11-20 wording below)

This section reflects the latest verified source, merged PRs and release records. The 2026-11-20 sections below it are preserved as history.

- **Central product principle (owner clarification 2026-11-22):** "Simple entries for the owner, automatic accounting in the background, professional accounting access for an accountant." Owner has zero accounting knowledge and keeps an Excel-like register (Date, Description, Amount and, when relevant, Voucher, Project, Qty, Rate, Supplier, Receipt); one database and one accounting engine serve simple daily entry and full accountant access.
- **Phase 1 is not a draft any more — it is released.** Easy accounting (health card, Summary, one-click category review, Trial Balance with register rows, plain labels/help, paid-from cash/bank) shipped in **2.7.1**; the Backup **Merge** paid-from gap listed below was closed in **2.7.2**. The "tested but not released" and "Remaining for you: Merge gap" statements in the 2026-11-20 table are now historical.
- **Live source:** `main` @ `91db0b9` (PR #58), `VERSION='2.7.7'`, `SCHEMA_VERSION=12`. **Live release:** Windows 2.7.7, signed seq 34, installed/updated by owner through signed updates. The "main @ 40100fa / live 2.7.0" statement below is historical.
- **Phase 2 in this repo is largely shipped, not pending selection:** budget-vs-actual, aging/statements, bank-import (2.7.3); recurring, estimates→invoices, audit-log view (2.7.5); inventory (2.7.6); payroll (2.7.7). See `docs/QUICKBOOKS_GAP_LIST.md` for the reconciled per-area status.
- **Still a real gap for this goal:** none for per-entry owner review of unresolved "paid from" sources — implemented on reviewed draft PR #61 (`opencode/windows-paid-from-review`), not merged or released, so released 2.7.7 still shows only a count. Shared Bill (one receipt across multiple items + grouping existing entries) is implemented on draft PRs #60/#62, not released — do not duplicate it. Tax and multi-currency are explicitly deferred by the owner; Android read-only summaries belong to Kiro.

## Status update (2026-11-20, later): part of Phase 1 is already built

Claude built part of Phase 1 on branch **`claude/windows-easy-accounting`** (draft PR into `main`). It is tested but not released. **Start from `main`** (this branch is being merged and released as 2.7.1), and don't redo these items:

| Phase 1 item | Status |
|---|---|
| 1. Health / setup checklist | **Done.** Summary tab health card with an "Everything adds up" reconciliation and quick checks (`windows/easyaccounting.py`, `GET /api/accounting/summary`). |
| 2. "Paid from" cash/bank | **Done.** Per-register default plus per-entry choice, new 1110 Cash in Hand and 1120 Bank Account, "Add a bank" in the entry form, and a negative-cash question that asks for a starting balance. **Remaining for you:** copy the `expense_paid_from:*` / `register_paid_from:*` choices in backup **Merge** (Replace already keeps them). |
| 3. Simple summary screen | **Done.** The Summary tab opens first in Accounts (per-register spend, spending heads, property purchases, owed to/by, money received). |
| 4. Trial Balance with register entries | **Done.** `?register=1`, on by default in the UI, with a "Journals only" toggle. |
| 5. Plain labels and help | **Done.** Plain names for 9100 and 9200, plus a one-line help under every Accounts tab (`SECTION_HELP`). Optional polish: tooltips on individual column headers. |
| 6. New-category prompt | **Done.** The Overview reminder (`GET /api/accounting/checks`) covers new categories and registers without cash/bank, with an Open button. |

**Phase 1 is complete.** Your next work is the Merge gap above, then **Phase 2** (start with `docs/QUICKBOOKS_GAP_LIST.md`). Design rule from the owner for every new feature: *the owner keeps making simple entries; the app builds the accounting automatically and only asks, in plain words, when something is truly needed. A Settings switch can show the full accountant screens for a professional.*

Tests already in place: `windows/tests/test_easyaccounting.py` and `windows/tests/e2e_easyaccounting.cjs`. Evidence: `windows/docs/ux-evidence/windows-easy-accounting/`. Extend these when you add "Paid from"; the health card's `paid_from` check should drop to zero for entries you classify.

## Where things stand (verified 2026-11-20)

- **Repository:** `Muhammadusamataj/KHARCHABOOK-LITE`, branch `main` at merge commit `40100fa` (PR #31). This is the exact released Windows 2.7.0 source.
- **Released:** Windows 2.7.0, stable, signed update sequence 27, in `KHARCHABOOK-LITE-UPDATES` (`windows-v2.7.0`). It is installed on the owner's PC. Android 1.0.9 is unchanged.
- **Data format:** schema 12 (`windows/store.py`, `SCHEMA_VERSION`). Backup format 2.
- **Accounting modules:** `windows/accounting.py`, `payables.py`, `receivables.py`, `credits.py`, `cashbank.py`, `bankrecon.py`, `trialbalance.py`, `profitloss.py`, `balancesheet.py`, `projectreport.py`, `journalcorrection.py`.
- **Accounting UI:** `windows/static/accounting.js` and the related `*.js` files.
- **Tests:** `windows/tests/test_*.py`, run with `KHARCHABOOK_HOME` pointing at temp folders through `tests/test_backend.py` `Env`.
- **Owner's live state:** 3 registers, 52 entries. All 22 category mappings were approved on 2026-11-20. P&L and Project Report reconcile with register totals; the plot purchase is correctly treated as an asset (1200 Plot Acquisition).
- Read first: `AGENTS.md`, `docs/MASTER_GOAL.md`, `docs/ACCOUNTING_GAP_ANALYSIS.md`, `PROGRESS.md`.

## What confuses the owner today (the problems to solve)

1. **Accounts looked empty after the update.** Register entries only count once each category is approved in Mapping Review. Nothing told the owner this or pointed them to the step.
2. **Trial Balance shows 0 = 0.** It counts posted journals only. Ordinary register expenses are derived rows, not journals, so they are left out.
3. **Every register expense credits "9100 Unresolved Payment Source".** The app never asks whether the money came from cash or from a bank account.
4. **A new category appears later as "9200 Unreviewed Classification".** Nothing tells the owner to review it.
5. **Accounting words without explanation:** debit/credit, journal, posting account, normal balance, reversal and so on.

## Phase 1 goal: "Easy accounting" (do this first)

Implement it in small, separately tested commits on a new branch from `main` (for example `opencode/windows-easy-accounting`), with a draft PR into `main`.

### 1. Accounting health / setup checklist (top of the Accounts screen)
A plain-language card that shows only what needs action, each item with a button that opens the right place:
- "N categories need a quick check" → Mapping Review, filtered to unreviewed.
- "N entries don't say if paid by cash or bank" → see item 2 below.
- "Everything reconciles ✓" when register totals = P&L expenses + asset purchases (show the numbers).

### 2. "Paid from" (cash / bank) on expenses
- Add an optional **Paid from** choice to the Add/Edit Expense form, using the existing reviewed cash/bank accounts (`cashbank.py`).
- Add a register-level default, so the owner doesn't have to choose every time.
- Add a bulk "set paid-from for these entries" action with a preview and confirmation. It must be reversible from History.
- Keep the stored entry unchanged. Store the choice as accounting classification, in the same style as the existing mappings or a new additive table. Don't infer it. Entries with no choice stay on 9100 and appear in the health card.
- Any schema change must be **additive**, must make a verified pre-migration backup, and needs a recovery test (see Rules).

### 3. Simple summary screen ("Mera Hisaab" / Summary)
- One page in simple words:
  - total spent per register and per main head (material, labour, fees…),
  - money received (invoices/receipts, if any),
  - what is owed to suppliers (payables) and by customers (receivables),
  - cash/bank balances, when paid-from is known.
- Every number links to the entries behind it.
- Add a toggle to show or hide the full accountant reports (Trial Balance, P&L, Balance Sheet). They stay available but aren't the default view.

### 4. Trial Balance that matches what the owner sees
- Give Trial Balance an option, on by default, to include derived register rows so it isn't 0 = 0.
- Keep it read-only, and make it balance the same way the account ledger does.
- Clearly label posted journals and register-derived rows. Never invent a balancing figure.

### 5. Plain-language labels and help
- Add a short helper line or tooltip for each accounting term and tab.
- Use simple names, e.g. "Unresolved Payment Source" → "Paid from: not set yet", "Unreviewed Classification" → "Category not checked yet".
- Don't rename stored account codes or IDs.
- English UI text is fine. Keep it short and friendly; the owner reads Roman Urdu/English.

### 6. New-category prompt
- When a new category appears (from Windows or a phone sync), show it in the health card and give the owner a one-click "use suggested account".

### Phase 1 acceptance
- Unit tests for each item, plus a disposable-data Edge workflow with screenshots under `windows/docs/ux-evidence/windows-easy-accounting/`.
- Test at 1280×720 and at narrow width, in light and dark themes.
- Reconciliation tests:
  - register totals = P&L expenses + asset purchases,
  - Trial Balance is balanced, both with and without derived rows,
  - cash/bank balances match the entries assigned to them.
- No existing test regresses. Run the suites listed in `PROGRESS.md`, but **don't run the relay classes in `test_sync.py`**.
- Before any implementation, update `docs/ACCOUNTING_GAP_ANALYSIS.md` with what exists and what is missing for this phase.

## Phase 2 goal: QuickBooks-style coverage (after Phase 1 is accepted)

Start by writing `docs/QUICKBOOKS_GAP_LIST.md`. For each item, give its status in the source (exists / partial / missing), the evidence, and a suggested order. Don't build anything until the owner picks from the list. Candidates:
- Items and inventory, stock in/out, valuation.
- Purchase orders and supplier bills from POs.
- Estimates/quotations converted to invoices.
- Recurring entries (monthly rent, salary).
- Sales tax / GST / withholding tax, if the owner needs them.
- Payroll / staff salary register.
- Budgets vs actual per project. Project budgets partly exist; check them.
- Receivable/payable aging reports and supplier/customer statements.
- Bank statement import (CSV) feeding the existing reconciliation.
- User roles and permissions on the desktop, plus an audit log view.
- Multi-currency. Probably not needed; confirm with the owner.
- Android: read-only accounting summaries. Android work is owned by Kiro, so coordinate first.

## Rules (from the master goal; these don't change)

- **Never touch live data.** Live data is under `I:/KharchaBook_Data`, and `C:/Users/abc/KharchaBookLite` is a junction to it. The installed app is at `I:\KharchaBook Lite`. Use disposable `KHARCHABOOK_HOME` folders only.
- **Preserve history:** original financial IDs, voucher references, dates, timestamps, amounts, attachment bytes, recovery archives and signing keys.
- **Don't infer:** no revenue, cash, capital or balancing entries guessed from expense totals. Every account ledger must reconcile with its source, and every bill or payment is counted exactly once.
- **Schema changes:** additive only, with a verified pre-migration backup and a recovery test.
- **No releases from this task:** no version bump, packaging, signing, publishing, merging to `main` or installing without the owner's explicit approval.
- **Keep the app's spirit:** fast expense capture, the Plot and General registers, quantity/rate basis, discounts, receipts, documents, search, exports, backup/merge, offline use, phone sync and signed updates must keep working.
- **Status words:** keep "implemented", "tested", "packaged", "signed", "published", "installed" and "owner-confirmed" distinct in every report. Make small commits with clear messages.
- **Coordination:** Android acceptance and fixes belong to Kiro. Record progress in `PROGRESS.md` and the handoff before stopping.

## Done means

Phase 1 is complete when the owner can open Accounts and, without knowing accounting:
- see that everything reconciles,
- see what needs a quick check and fix it with one click,
- see where money came from (cash or bank),
- read a one-page summary in simple words.

All of it must be tested on disposable data and sit in a draft PR waiting for the owner's approval.

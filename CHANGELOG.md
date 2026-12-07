## Unreleased: Hisaab Saathi (Windows)

- New on Plot registers: **Hisaab Saathi**. Tell it in plain Roman Urdu or English what came to site, what was used on which stage and whom you paid. It shows a draft line by line, asks when something is unclear (for example 8.5 kg or 8.5 ton, which purchase a delivery belongs to), and saves only when you press "Theek hai, save karo". If the books changed after the preview, it asks you to look again before saving.
- It brings register purchases into Construction Stock (including a delivery made of several purchases, such as a 7 ton balance plus a 5 ton new order), records stock used per stage, and adds labour entries linked to their stage. Figures are never guessed: every number in the draft is one you typed or one the books already hold.
- "Kya missing hai" lists purchases not in stock, deliveries still due, stages without labour, and entries whose note names a stage but which are not in its costs, with one-press fixes.
- Optional cloud AI (Claude or Gemini with your own API key, saved protected on this PC). For Claude, Anthropic's server-side fallback is on: if the chosen model is busy, Anthropic may answer with another Claude model. Sent: your message, stage and item names, today's date and the draft lines. Never sent: register entries, amounts from your books, receipts or the database (answers you pick from a list stay on this PC). Whatever you type yourself, names included, is sent. Without a key it uses your own AI server, then built-in rules.

## Windows 2.7.31 stable (2026-11-30)

- Needs Attention has a **No Voucher** filter and **Select all shown** for the current register. Selecting rows does not assign or change vouchers.

## Windows 2.7.30 stable (2026-11-30)

- Expense entry suggests categories and accounting heads. You can apply a suggestion and review it by saving; existing reviewed mappings are preserved.
- Paid to shows previously linked parties. Bank Reconciliation flags a unique exact match. Overview shows registers that still need a Cash or Bank choice, and the starting-balance form guides review.
- Includes the 2.7.29 receipt Restore and Merge Undo fixes. Data format 12; signed update sequence 58.

## Windows 2.7.28 stable (2026-11-29)

- Settings > Software Updates now lets you choose how often the app checks for updates: every 30 minutes, every hour, or every day (default). Checks stay silent and only read the small signed list.
- You can also choose what happens when an update is ready: Ask me (default, Install button), Auto install (opt-in), or Off (manual only).
- Auto install runs only after the publisher signature and file fingerprint are verified, only while no entry/form is open, and after a verified backup; you can still go back to the previous version.
- No change to entries, accounting, reports, receipts or data format (12). Signed update sequence 56. Sandbox upgrade 2.7.27 -> 2.7.28 PASS; public feed verification PASS.

## Windows 2.7.27 stable (2026-11-29)

- Nine accounting correctness fixes from the deep audit, all reproduced on the installed app before fixing: a journal reversal followed by an archive no longer reverses the same bill or invoice twice; one payment can no longer be counted as both a contractor advance and a bill settlement; deleting a linked bill payment reverses its posting and leaves the bill for review; advances are counted once in the easy summary; archived bills and invoices no longer stay owed in party ledgers; paying a bill after its supplier is linked as a contractor no longer splits the payable control; a register with open bills, invoices or bank records can no longer be deleted; bank-paid register entries are available as lines in bank reconciliation; payroll paid/balance follows the linked register entry.
- No data-format change. Existing entries, voucher numbers, dates and receipt bytes are unchanged. No new feature; automatic download still does not install anything.
- Signed update sequence 55. Sandbox upgrade from 2.7.26 PASS; public feed verification PASS.

## Android 1.0.15 (2026-11-26)

- Receipt photos are read on the phone: after "Take photo" or "Choose file", the app suggests the total, date, shop and bill number ("From the receipt: ... [Use these]"). Google ML Kit text recognition runs inside the app (model bundled, no internet, nothing leaves the phone); the rules are the same as Windows, so both suggest the same values. Nothing is filled until you tap; the photo is attached either way. Settings > Smart entry help switches it off.
- No change to totals, vouchers, receipts or sync.

## Android 1.0.14 (2026-11-26)

- Smart entry help on the phone, the same rules as Windows: "Cement 50 bags @1250" is understood and offered as qty x rate = amount (one tap fills it, nothing is applied by itself); a gentle warning when an amount looks like an extra or missing zero compared with past entries for the same item. Works offline on the phone; no AI model and no download. Settings > Smart entry help can switch it off.
- Optional "Paid to" (person or shop) on new phone entries; Windows receives it as the entry's supplier name, so it shows under Paid to and in "kis ko kitna diya". Not offered when editing an entry that is already on Windows.
- Updates are checked automatically once a day (only the small signed list; Settings > Check automatically). When a verified newer version exists, Home says so; the download starts only when you tap (its size is shown first) and Android always asks before installing.
- No change to totals, vouchers, receipts or sync rules. Works with Windows 2.7.16 and newer.

## Android 1.0.10 stable (2026-11-23)

- The same four read-only financial insights as Windows (Mera Hisaab, Udhaar, Party Ledger, Project Summary), built from the existing verified Windows snapshot. No new postings and no invented balances.
- Signed build 110, sequence 11. Vivo upgraded in place through the app's signed GitHub-release flow (no ADB install); pairing, entries, vouchers, receipts, balances and preferences preserved.

## Windows 2.7.11 stable (2026-11-23)

- Encrypted read-only financial snapshot route for Android plus the four read-only financial insights in Windows; daily entry, registers and accounting unchanged.
- Signed sequence 38, installer SHA-256 `35af4fb86152689f4b0ddae2af36312f92fc2bc33befa4dba7eba2baa7f57850`. Sandbox 2.7.10→2.7.11 and public-release verification PASS; in-place production upgrade PASS after a verified backup.

## Android 1.0.9 stable

- Quiet Precision Android layout, Photo first, exact amount search, amount sorting and improved Wi-Fi rediscovery.
- Signed build 109, sequence 10. Owner upgrade confirmed. Signed automatic feed verified.

# Changelog

## Unreleased ΓÇö Android Quiet Precision

- Refine Home, Registers, Add/Edit Expense, Entry Detail and Settings with the same layout and colors. Keep Photo first, Supporting Documents, receipt, pairing and signed update actions.
- Put description and amount first with a pinned Save and Cancel bar. From Home or Settings, choose the target register before adding when multiple registers exist.
- Show the five most recently created entries on Home, opening each entry in its original register context. Keep amount sorting, creation-date filters and exact register search in the same interface.
- Keep late Photo first results out of reopened registers after leaving the original capture screen.
- Avoid blocking Wi-Fi rediscovery on repeated disk writes while keeping request counters durable across restart.

## Unreleased ΓÇö Android register search

- Match numeric queries against the exact amount, including formatted rupee amounts within combined searches. Support expense date searches and exact voucher searches such as `voucher:V90`.
- Keep delayed search refreshes inside the active register so Back during typing no longer causes a focus error.

## Unreleased ΓÇö Android register usability

- Add amount-highest-first sorting to Android registers. Sorting composes with search and entry-creation-date filters and does not change financial totals.


## Windows 2.6.7 stable and Android 1.0.8 testing prerelease

- Allow explicitly authorized paired phones to queue and edit confirmed Windows register entries through direct encrypted sync.

## Windows 2.6.6 and Android 1.0.7

- Add optional rate basis per 1, 10, 100, 1,000 or a custom quantity, and require confirmation for unusually large totals.
- Preserve rate basis across supported sync, Windows Excel round-trips and backup restore.
- For earlier Windows changes, see [Windows changelog](windows/CHANGELOG.md).

Windows startup fix (development): Start with Windows now recognizes Setup-registered custom install paths. Four focused checks passed. Packaged upgrade and Windows sign-in verification pending.

Windows 2.6.8 (signed sequence 19): custom install startup verified in Windows Sandbox. Signed 2.6.7 upgrade preserved the disposable database and attachment hashes. Enabled Start with Windows from General and verified tray launch with --tray. Android remains 1.0.8.

## Quiet Precision (in development)

- Refine desktop and Android styling while retaining existing controls and handlers.
- Android register: group the existing sort and entry-creation-date selectors in a compact, phone-width toolbar; local web bundle built from source, no APK built; focused browser screen suite passed 16/16 on synthetic data, with native phone verification pending. See the before/after captures linked from `PROGRESS.md`.

- Record additional packaged report, backup/restore and responsive layout acceptance, and consolidate the parity matrix.

- Quiet Precision draft: 14 additional risk-based workflows passed. [Evidence and remaining gates](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md).

===== MAIN HISTORY PRESERVED (integrated from current main) =====
## Unreleased ΓÇö Windows shared bill / receipt for a multi-line Voucher (schema unchanged)

- Add a clearly labelled Shared Bill / Receipt section to New Voucher. JPG, PNG, WebP and PDF files are validated and previewed locally before saving; one original bill is attached after the item rows are saved and can be retried safely if that upload fails.
- Keep every item as an ordinary expense with its existing register, date, voucher, category, rate calculation, amount and timestamp. Add only metadata (`purchase_groups_v1` in `app_meta`) with a stable group id and the exact member expense ids; never infer membership from a voucher number and never post a group-total expense.
- Open the same original bill from every related item (register paperclip or Entry Preview). The shared-bill viewer lists all current group items and the group total, and states that no second expense was posted. Replace/delete/undo keeps history and file ownership intact; ordinary Single Expense entries are unchanged.
- Reuse immutable content-addressed attachment storage: the original bytes are stored once under `group:<gid>` and exported once in receipts/Bill Book, while every item is indexed to those pages. Needs Attention counts the shared bill for each item without duplicate-receipt warnings.
- Make backup Replace/Verify preserve group identity, exact membership and exact receipt SHA-256. Restore/Merge of groups is explicit opt-in (`include_purchase_groups`), previewed and idempotent; ordinary Merge never adds groups silently.
- Add focused Python and Edge coverage plus 1280/480 light/dark screenshots under `windows/docs/ux-evidence/shared-bill/`. No version bump, package, signing, publish, release, live-data change or Android change.

## Unreleased ΓÇö Windows journal correction (schema unchanged)

- Add a Journal Corrections tab in the Accounting workspace and a register-menu entry that lists every posted journal with its exact debit/credit lines, source, date, register, party and review status from the journal source only.
- Add a reviewed compensating reversal for an arbitrary posted journal: every original line is copied with its debit and credit swapped into one balanced journal, marked `needs_review`, with `reversal_of` set to the original. The original journal and its lines are never rewritten; both versions stay in append-only history and cancel in the account and party ledgers.
- Replay-protect the reversal by operation ID, guard against a second reversal of the same journal (and reject reversing a reversal), and validate the reason and inputs. No revenue, cash, capital or balancing figure is inferred or invented.
- Expose GET /api/accounting/journals and POST /api/accounting/journals/reverse; no schema change (journals already carries source_kind/source_id/op_id/needs_review/reversal_of), package, signing, version bump, release, live installation or merge.

## Unreleased ΓÇö Windows project report (read-only, schema unchanged)

- Add a read-only Project Report tab in the Accounting workspace that scopes the same reviewed account-ledger rows the P&L and balance sheet use to one register (project).
- Report income from posted invoice journals, expenses from reviewed register classifications and posted bill journals, and outstanding contractor advances from the reviewed advances account; show per-account detail with amounts, line and review counts.
- Every figure reconciles with that project's account ledger. Unreviewed classifications are disclosed, not guessed; no cash, capital, revenue or balancing figure is inferred from expense-register totals. Register selector and from/to date validation, report posts no journal and changes no register.
- Expose GET /api/accounting/project-report; no schema change, package, signing, version bump, release, live installation or merge.

## Unreleased ΓÇö Windows balance sheet (read-only, schema unchanged)

- Add a read-only Balance Sheet tab in the Accounting workspace presenting assets, liabilities and equity as of a date, from the same reviewed account-ledger rows the P&L uses, so every figure reconciles with its account ledger.
- Retained earnings are cumulative reviewed income less expenses and tie to P&L net; the accounting equation balances only because every posted journal and derived reviewed row balances, never through a plug or a cash, capital or balancing figure inferred from expense-register totals.
- Show per-account debit, credit and normal-balance-adjusted balance, section totals, a balance difference and review counts. Unreviewed classifications and the opening-balance offset are disclosed, not guessed; an as-of date is validated and applied cumulatively as a point-in-time snapshot.
- Expose GET /api/accounting/balance-sheet; the report posts no journal and changes no register. No schema change, package, signing, version bump, release, live installation or merge.

## Unreleased ΓÇö Windows profit and loss (read-only, schema unchanged)

- Add a read-only Profit & Loss tab in the Accounting workspace that reports revenue and expenses for a selected period from the same account-ledger row source the account ledgers use, so every figure reconciles line for line.
- Revenue comes only from posted income journals (invoices credit income, credit notes and refunds reverse it). Expenses come from expense-account ledger rows: posted bill journals plus reviewed register-expense classifications. No cash, capital, revenue or balancing figure is inferred from expense-register totals.
- Ambiguous register classifications stay in the review account and are disclosed as unclassified amounts and line counts, never guessed as expenses. Revenue, expense, net profit/loss totals, per-account detail, line counts and review counts are shown with from/to date validation.
- Expose GET /api/accounting/profit-loss; the report posts no journal and changes no register. No schema change, package, signing, version bump, release, live installation or merge.

## Unreleased ΓÇö Windows trial balance (read-only, schema unchanged)

- Add a read-only Trial Balance tab in the Accounting workspace that sums debits and credits by account for a selected period from reviewed journal lines only.
- Totals, difference and balance status come from balanced journals; every account row reconciles with its account-ledger journal lines, and no figure is inferred from expense-register totals.
- Expose GET /api/accounting/trial-balance with from/to date validation and posting and review counts; the report posts no journal and changes no register.
- No schema change, package, signing, version bump, release, live installation or merge.

## Unreleased ΓÇö Windows bank reconciliation (schema 12)

- Add bank statement lines recorded on a reviewed cash/bank account as external evidence. Recording a line never posts a journal, changes a register expense or infers a cash movement.
- Add explicit clearing that matches one statement line to one reviewed GL posting on an active cash/bank account with the same amount and direction; replay-protected and counted once. A transfer is never silently reconciled.
- Add reversal of a clearing and a confirmed archive, both keeping full history; corrections never overwrite a match or a statement line.
- Produce a reconciliation report with book/statement money in and out, cleared/uncleared counts and an unexplained difference so each ledger reconciles with its journal source.
- Make backup Restore/Merge bank-reconciliation opt-in with stable IDs and digests, added/already-here/conflict/unmatched counters and no duplicate financial events on a second restore.
- Additive v11 -> v12 migration with a verified pre-upgrade recovery point and a migration/rollback drill on disposable data. Schema assertions in the accounting, payables and receivables tests updated to 12.

## Unreleased ΓÇö Windows cash/bank accounts and transfers (schema 11)

- Add reviewed cash/bank accounts tied to an active asset account in the Chart of Accounts. Selecting the posting account is the review act; same-name accounts are never merged automatically and unreviewed accounts cannot be a transfer source.
- Add transfers between two distinct reviewed cash/bank accounts. Each transfer posts one balanced journal (debit destination, credit source) and is counted once by stable operation ID and replay digest. No register expense, voucher, amount or balance is rewritten and no cash movement is inferred from expense-register totals.
- Add reversing corrections that post a compensating journal and restore both account balances, plus a confirmed archive that keeps full history. Retries replay original IDs; corrections reverse journals instead of overwriting them.
- Make backup Restore/Merge cash/bank opt-in with stable IDs and digests, added/already-here/conflict/unmatched counters and no duplicate financial events on repeated restores.
- Additive v10 -> v11 migration with a verified pre-upgrade recovery point and a migration/rollback drill on disposable data. Schema assertions in the accounting, payables and receivables tests updated to 11.

## Unreleased ΓÇö Windows customer credit notes (schema 10)

- Add explicit customer credit notes with a party, reference, description, credit date, amount and reviewed income posting account. A credit debits the reviewed income account and credits Accounts Receivable; no cash/bank account is involved and no revenue or cash is inferred from expense-register totals.
- Apply a credit to one or more explicit customer invoices. Allocations must add up to the credit amount and fit each invoice's credit-adjusted outstanding balance, so a later receipt cannot over-collect.
- Record a reversing correction that posts a compensating journal and releases the allocations, plus a confirmed archive that keeps full history. Retries replay original IDs; corrections reverse journals instead of overwriting them.
- Keep every credit and allocation separate from the expense registers: no voucher, amount, balance or receipt in Plot/General is rewritten by any credit event.
- Make backup Restore/Merge credits opt-in, with stable IDs and digests, added/already-here/conflict counters and no duplicate financial events on repeated restores.
- Additive v9 -> v10 migration with a verified pre-upgrade recovery point and a migration/rollback drill on disposable data.

## Unreleased ΓÇö Windows customer invoices and receipts (schema 9)

- Add explicit customer invoices with a party, reference, description, invoice/due dates and an amount. An invoice posts a receivable debit and a reviewed income credit; income is recognised only from the invoice document, never inferred from expense-register totals.
- Add receipts that reduce the receivable against a reviewed deposit account, with partial allocation, a final paid state and reversing refunds. A blank deposit account stays explicitly unresolved for review and is never assumed to be Cash.
- Record invoice edits by revision check, reversible receipt-link corrections and confirmed archive. Corrections reverse prior journals instead of overwriting history, and retries replay the original IDs.
- Keep every invoice and receipt separate from the expense registers: no voucher, amount, balance or receipt in Plot/General is rewritten by any receivable event.
- Make backup Restore/Merge receivables opt-in, with stable IDs and digests, added/already-here/conflict counters and no duplicate financial events on repeated restores.
- Additive v8 -> v9 migration with a verified pre-upgrade recovery point and a migration/rollback drill on disposable data.

## Unreleased ΓÇö Windows reviewed opening balances (schema 8)

- Add reviewed account opening balances with effective date, debit/credit side, amount, note, reviewer timestamp and stable revision. Each save posts one balanced journal against a visible reconciliation counterpart; no cash, capital or balancing entry is inferred from register totals.
- Corrections reverse the earlier review journal and keep it in history rather than overwriting it. Save is idempotent by operation ID, and repeated backup Restore/Merge add no duplicate opening-balance journals.
- Add the Opening Balances section to the Quiet Precision Accounts workspace with visible Save/Cancel and light/dark support.
- Additive v7 -> v8 migration with a verified pre-upgrade recovery point, backup-failure abort and rollback drill on disposable data.

## Unreleased ΓÇö Windows automatic accounts and ledgers

- Add schema 7 with a stable automatic Chart of Accounts, party master, reviewed mappings and balanced posting helpers without rewriting original register rows or receipts.
- Add Quiet Precision account and party ledgers with brought-forward amounts, running balances, period totals, linked entries/receipts and reused Excel/PDF exports.
- Keep historical classification and same-name parties unresolved until reviewed, and keep ordinary register expenses derived rather than invented journals.
- Add reviewed accounting selectors to new expenses, bills and payments; blank payment sources remain explicitly unresolved.
- Make backup Replace/Merge accounting opt-in, with stable IDs, conflict counters and no duplicate financial events on repeated restores.

## Unreleased ΓÇö Windows Payables UI and recovery

- Open Payables from the register menu. Record a bill, link or post payments, and review partial balances and reversals.
- Edit bill details with revision checks, correct an association without removing the underlying expense, and archive an eligible bill with confirmation.
- Include payable bills and payment links explicitly during backup Merge. Preserve local conflicts and skip incoming bills with unmatched active payments.

## Unreleased ΓÇö Windows Payables backend development

- Record supplier and contractor bills independently of spending, with due dates and computed unpaid, partial, paid and review states.
- Link existing expenses and reversals or post one reviewed payment together with its payable settlement, audit and retry identity.
- Verify the additive migration and encrypted Replace with disposable data. Payable Merge and the Windows interface remain in development.

## Unreleased ΓÇö Windows daily workflow integration

- Keep Expense Templates in verified book backups, with reviewed browser import and opt-in Merge.
- Save and reload named register filters. View supplier activity, vouchers and receipts from read-only Supplier History.
- Commit direct phone sync batches atomically, with per-operation validation rollback and one recovery checkpoint per committed request.

## Windows 2.6.14 ΓÇö 2026-11-16

- Windows: Fixed mouse and keyboard scrolling in Supporting Documents, Project File, Construction Schedule and Contractor Agreements. Dialog actions stay reachable while long content scrolls, and Project File sections keep their full height.

## Windows 2.6.13 stable

- Keep Save and Cancel clickable while notifications are visible. Undo stays clickable.

## Windows 2.6.12 candidate

- Fixed clipped details and wheel scrolling in Entry Preview and Add/Edit Expense. The dialog actions stay visible as details scroll.

# Changelog

## Unreleased ΓÇö Windows Quiet Precision

- Integrate the redesigned Dashboard, Register, Add/Edit, Entry Preview, Reports, Settings, Needs Attention, Budget, Contractor Agreements, Schedule and Project File on the Windows 2.6.9 baseline.
- Keep the receipt picker near amount and category in Add/Edit. Activate it by keyboard and keep the existing Save, Save & New and Cancel actions.
- Respect Windows system dark mode for both text and surfaces. Open fresh, register-scoped entries and receipt actions directly from Needs Attention.
- Give the receipt viewer larger controls and a keyboard-operable Replace button. Preserve replacement bytes and keep the receipt visible if Windows refuses removal.

## Windows 2.6.9 stable ΓÇö 2026-11-15

- Ship the Quiet Precision Windows layout for the dashboard, registers and expense forms.
- Load saved supplier details for the selected register when the optional supplier section opens. Collapse identical choices and refresh the list when the register changes.
- Start Save & New with blank supplier details and the normal Expense type. Keep keyboard focus within supplier fields when Enter is set to Next field.
- Keep voucher suggestions and Quick Entry refreshes scoped to the register that requested them. Changing registers clears an automatically filled voucher while preserving manually entered values.
- Give Edit Expense the same Undo window as the register delete action. Restore an optimistically removed row when the delete request fails.

- Show today's net spending alongside this month and all-time spending. Show a register balance separately when it differs from net spending.
- Publish Windows signed-update sequence 20. Keep Android 1.0.8 build 108 on the shared GitHub feed.

## Windows 2.6.7 stable and Android 1.0.8 testing prerelease

- Allow explicitly authorized paired phones to queue and edit confirmed Windows register entries through direct encrypted sync.

## Windows 2.6.6 and Android 1.0.7

- Add optional rate basis per 1, 10, 100, 1,000 or a custom quantity, and require confirmation for unusually large totals.
- Preserve rate basis across supported sync, Windows Excel round-trips and backup restore.
- For earlier Windows changes, see [Windows changelog](windows/CHANGELOG.md).

Windows startup fix (development): Start with Windows now recognizes Setup-registered custom install paths. Four focused checks passed. Packaged upgrade and Windows sign-in verification pending.

Windows 2.6.8 (signed sequence 19): custom install startup verified in Windows Sandbox. Signed 2.6.7 upgrade preserved the disposable database and attachment hashes. Enabled Start with Windows from General and verified tray launch with --tray. Android remains 1.0.8.

## Quiet Precision (in development)

- Refine desktop and Android styling while retaining existing controls and handlers.
- Android register: group the existing sort and entry-creation-date selectors in a compact, phone-width toolbar; rebuild the local web bundle from source. Browser screen checks passed 16/16 on synthetic data; no APK was built and native phone verification remains pending. See the before/after captures linked from `PROGRESS.md`.

- Record additional packaged report, backup/restore and responsive layout acceptance, and consolidate the parity matrix.

- Quiet Precision draft: 14 additional risk-based workflows passed. [Evidence and remaining gates](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md).

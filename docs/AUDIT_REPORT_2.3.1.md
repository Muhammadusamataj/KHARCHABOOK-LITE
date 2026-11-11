# KharchaBook Lite — Product Audit (v2.3.0) and Release 2.3.1

Approach: audit first, change only what has a real benefit.
- Every finding below cites the actual code: file and function.
- Every finding is backed by a test that was actually run, or by a measurement.
- Nothing was added just because other accounting apps have it.

**Summary**
- **Defects found:** one genuine financial-correctness defect (duplicate saves) and one date defect (yesterday's date carried over). Plus a handful of small reliability and usability weaknesses.
- **What is already strong:** everything else, including backups, encryption, transfer, attachments, updates and security. It was already solid and well tested, and was left alone.
- **Release:** a small update, **2.3.1**, is justified and prepared. There is no database change in it.

---

## Stage A — Audit report

### A1. Genuine bugs found and fixed

| # | Area | What happened (reproduced) | Evidence | Fix |
|---|---|---|---|---|
| 1 | **Duplicate saves (financial correctness)** | Pressing Enter twice quickly in Quick Entry, Ctrl+Enter twice in the expense sheet or voucher, or Enter twice in the dashboard Quick Add **saved the same expense twice**. All 4 paths were reproduced: each produced 2 rows. | `static/app.js` `bindQuick`/`bindQuickAdd`/`openExpense.submit` and `static/features.js` `openVoucher.save` had no in-flight guard. The disabled button didn't stop the keyboard shortcut. | A `busy` guard on all four paths. Verified **1 row each** in the browser and in the installed exe (`dbl.js`). |
| 2 | **Wrong default date after midnight** | "Default date: last used" kept **yesterday's** date for new entries when KharchaBook stayed open overnight. At month-end, entries would land in the **previous month** without anyone noticing. | `defaultDate()` used `S.lastDate`, kept for the whole session. | The last-used date now applies only on the **same calendar day**; otherwise the default is today. Batch entry of old bills on the same day still works. |
| 3 | **Screens not refreshed on a new day** | The dashboard's "This month", the quick-entry date and similar values didn't change at midnight or month-end until you navigated. | No day-change handling in `app.js`. | When the day changes, the view refreshes once (checked every minute and on window focus). It **never refreshes while you are typing or have a form open**. |

### A2. Implemented features — status

Classification key: **Good** = no change · **Improved** = refined in 2.3.1 · **Partial** · **Not needed**.

**Expense entry and keyboard** (`static/app.js`: `bindQuick`, `openExpense`, `attachAC`, `attachCatPicker`)

| Item | Status | Notes / evidence |
|---|---|---|
| Tab order | Good | DOM order matches the visual order. Enter→next follows the same order (`enterNext`). Sheets trap focus (`openSheet`). |
| Enter / Escape | Good | Enter saves, or moves to the next field (preference). Escape closes an open suggestion list first, then the sheet. In quick entry, Escape only leaves the field. Covered by the regression test. |
| Focus after save / cancel | Good | Quick entry → Description. Save & New → Description (tested). Closing a sheet returns focus to where you were (`sheetReturn`). |
| Save & New | Good | Fields reset; voucher and date are kept. Two fast consecutive entries are each saved once (tested). |
| Description autocomplete / recent | Good | History suggestions with category, sub-category, rate and amount. The list opens on click or ↓, not by itself (2.2). |
| Double submission | **Bug → fixed** | A1-1. |
| Validation and error feedback | Good | Invalid fields are highlighted, with focus moved to them and a short message. The server re-validates everything (`store.clean_expense`). |
| Long descriptions / inline edit | Good | Fixed in 2.2.1: they wrap and the inline editor auto-grows. |
| Amount format / decimals | **Improved** | Amounts are whole rupees, as in your original Excel. `1450.6` used to round silently. The sheet now says "Saved as Rs 1,451 (whole rupees)". |
| Several expenses quickly | Good after fix | Quick entry, the voucher sheet (several lines at once) and Save & New, plus the guard. |
| **Unsaved-entry recovery** | **Not implemented → added (light)** | Before, a half-typed New Expense was lost if the sheet was dismissed (clicking outside, Esc), the window closed or the PC restarted. Now the fields only (never attachments) are kept on this computer and offered once next time ("Unsaved entry restored · Discard"). Drafts are **never saved as transactions** and expire after 7 days. Tested: dismiss + reload → restored; after saving → cleared. |

**Duplicate protection**

| Workflow | Status | Evidence |
|---|---|---|
| Excel import | Good | Duplicates are detected with counts taken into account, and shown in the preview (`importer.mark_duplicates`). |
| Backup merge | Good | Matching by stable ID plus a fingerprint, with duplicates skipped and per-entry conflict choice (`backup.plan_merge`). Merging twice adds nothing (tested). |
| Manual entry | **Not implemented → added (subtle)** | After saving, if the same register already has an entry with **the same date, the same amount and the same description**, the confirmation says "possible duplicate", with Undo. It never blocks or merges anything. Matching on description only avoids false alarms on voucher lines with equal amounts. Tested in `store.similar_expense` / `test_v231`. |

**Monthly reporting** (`app.py` `dashboard`; `static/app.js` `periodRange`/`viewReport`; `report_pdf.py`)

| Question | Answer from the code |
|---|---|
| 1. Current month shown automatically? | The dashboard shows "This month" with a comparison to last month and a 12-month chart. Registers show all entries. Reports default to *All Time*. |
| 2. Switch to previous months? | Before: *This Month*, *Last Month*, *This Year* or a *Custom* range. **Improved:** the Report period list now also offers **every earlier month that has entries**, e.g. "July 2026". |
| 3. All months? | Yes: *All Time*, the full register, search. |
| 4–5. Totals and running balance correct? | Yes. The July 2026 figures in the app (5 entries, Rs 559,875, brought forward Rs 20,319,000, closing Rs 20,878,875) matched an **independent recomputation** and the monthly PDF exactly. The running balance is cumulative from the opening amount. |
| 6. Dashboard updates when the month changes? | **Didn't before.** Now it does (A1-3). |
| 7. Monthly PDF? | Yes: pick a month, then PDF or Excel (Excel in the unchanged original layout). The one-page summary also works per month. |
| 8. Date filters intuitive? | Register: from/to date filter plus search. Reports: period list (improved). |
| 9. Previous month's data at month change? | **Nothing happens to it.** No archiving, no carry-forward entries. The balance simply continues. |
| 10. Earlier expenses searchable, editable, exportable? | Yes, all of them. Every edit is in Change History, with undo. |
| **Monthly closing** | **Not implemented — recommend Skip.** It's a single-user book: Change History, Undo, Recently Deleted, safety copies and daily backups already protect history. A lock would block legitimate corrections of old bills and complicate restore and merge, with no real benefit for you. If you ever want a guard, the safest form is an optional *"ask before editing entries older than N days"* (not a lock). Not implemented. |

**Attachments** (`attachments.py`, `backup.py`, `static/attach.js`)

| Item | Status |
|---|---|
| Attachment ↔ expense link | Good. Permanent IDs; `attachments.expense_id`; tested through restore and merge. |
| Survives restart / transfer | Good. Tested in the exe, on a 2nd PC, and byte-identical after the update. |
| Integrity / missing files | Good. SHA-256 checks on save, on backup, on restore and in **Check Receipts**. A backup refuses to run if a file is missing (never a false success). |
| Entry deleted → restored | Good. Receipts stay linked and come back with the entry. |
| Orphan files | Good. Files are deleted only when nothing refers to them, after 2 days. Removed receipts are purged after 30 days. Receipts of *deleted entries* are kept as long as the entry can be restored (by design; a few KB to MB). |
| Duplication | Good. Content-addressed storage: the same bill is stored once. |
| Storage reporting | Good. Settings › Data & History › Bills & receipts. **Improved:** each backup destination now shows how many automatic backups it holds and their total size. |
| Backup size growth | **Note.** Each backup is self-contained, so with *Keep 30* the folder holds about 30 × (data + receipts). With heavy photo use this grows. 2.3.1 makes it visible and adds *Keep 5 / 20* options. Incremental backups are **not recommended**: they would make transfer files no longer self-contained, with high complexity and risk. |
| Compression | **Improved.** Phone photos are compressed by default (readable, about 300–600 KB). Files added **on the PC now keep their original bytes** unless you tick *Compress*; before, it was ticked by default on the PC too, and "Replace" always compressed. Originals are never modified afterwards. |
| File validation / paths | Good. Real type is sniffed from the content; full image decode; bomb guard; PDF completeness and active-content check; hash-based names. Tested with renamed .exe, HTML-as-PNG, JavaScript PDFs, truncated files and `../` paths. |
| Mobile viewing | Good. Confirmed by your own testing. Phones need a signed-in session to view files. |

**Backup / restore** (`backup.py` `BackupManager`, `make_backup`, `inspect`, `plan_merge`, `apply_merge`)

| Item | Status |
|---|---|
| Scheduling | Good. Hourly / daily / weekly / on close, only when changed, no overlapping jobs, retry back-off. |
| Retention | Good. Per destination (now 5–365). Safety copies keep 20; upgrade snapshots keep 10. |
| Encryption | Good. AES-256-GCM, scrypt key derivation, streamed chunks, detection of reordering and truncation, password protected by DPAPI. |
| DB + receipt consistency | Good. Snapshot first; files are immutable and never removed while referenced; maintenance runs only at start-up. |
| Backup validation | Good. Integrity check, SHA-256 of the database and of every receipt, ZIP read-back, `.part` then rename. |
| Restore validation | Good. Everything is checked in a temporary folder before anything changes. A safety copy and Undo are always available. |
| Status / history | Good. Sidebar status; per-destination last save, errors and retry; honest Google Drive state; list of backups. |
| PC-to-PC, Merge/Replace, conflicts | Good. Tested repeatedly (Wine, two PCs). |
| Interrupted operations | Good. Temporary files plus verification; damaged or truncated files are refused. |
| Older backups | Good. 1.x raw database, 2.0 / 2.1 / 2.2 plain and encrypted, and 2.2 backups made after a rollback, all restore. |
| **Backup Health Check** | **Partially there → small addition.** Integrity was already checked when *making* and when *restoring* a backup. What was missing was a way to test an existing backup file without starting a restore. **Added:** **Verify** next to each backup. It runs a full test restore in a private temporary folder (decrypting with the saved password, checking every fingerprint and the database), then deletes the folder. **Your live data is never opened for writing** (tested: database unchanged, temporary folder removed). |

**Dates and financial accuracy**

| Item | Status |
|---|---|
| Register, history and toasts | Good. Unambiguous "5 Mar 2026". |
| PDF and Excel | Good. **DD/MM/YYYY** (`report_pdf.dshort`; Excel `number_format='dd/mm/yyyy'`; unchanged). |
| Import | Good. Assumes dd/mm, and flags ambiguous rows ("Day/month assumed"). |
| **Date fields (picker)** | **Not an app defect, but worth fixing on your PC.** Native date fields follow the **Windows "Short date" format**. Your screenshot showed `11/10/2026` (US MM/DD). I tested whether the app can force DD/MM: the browser language flag has no effect, but the operating-system locale does (verified both). **Recommended (no code):** Windows Settings › Time & language › Language & region › Regional format › *Change formats* › Short date = `dd/MM/yyyy`. This also makes Excel consistent. On phones the date picker follows the phone's own region setting. Storage stays ISO `YYYY-MM-DD`, unchanged. |
| Decimal / rounding | Good. Whole rupees (`INTEGER`), the same as the original Excel. Qty × Rate is rounded once. A notice now appears when decimals are typed. |
| Large values | Good. Up to 10¹³, well within exact JavaScript and SQLite integer range. |
| Running balance, debit/credit, category and monthly totals | Good. Verified independently (see monthly reporting). Adjustments subtract. |
| Editing past entries | Good. Balances are recalculated and the change is in history with undo. |
| Excel export | Good, **unchanged**. Compared cell by cell before and after every update, and against v1. |

**UI / UX**

| Item | Status |
|---|---|
| Light/dark, contrast, focus rings | Good. axe-core WCAG 2.1 AA: **0 violations** across 13 screens × 2 themes. |
| Long descriptions, amount column | Good (2.2.1). |
| **Notifications** | **Improved.** The stacking itself was already sensible (at most 3, and a new "Undo" toast replaces the previous one). But toasts were limited to **half the window width** (a CSS centering bug), so they were cramped into a narrow column on phones, as your phone screenshot showed. They now use the available width. |
| Dialogs, empty states, loading | Good. |
| Window resize / DPI | Placement logic is unit-tested. Real scaling needs your Windows PC. |

**Performance / reliability / security**

| Item | Status / measurement |
|---|---|
| SQLite | Good. WAL, transactions, integrity check at start, recovery mode, additive migrations with snapshots. |
| 20,000-entry register (measured) | Register 185 ms · dashboard 61 ms · suggestions 84 ms · backup 168 ms · Excel 5.1 s (unchanged original Excel writer; acceptable). |
| Table rendering | Good. The newest 1,000 rows are shown first. |
| LAN access | Good. PBKDF2 passcode, HttpOnly SameSite=Strict cookies, lockout, expiry after 30 days idle or 90 days maximum. Admin actions are PC-only. |
| Local web security | Good. Host allow-list (DNS rebinding), X-KB header plus Origin (CSRF), CSP. Attachments use the same-origin resource policy. |
| Updates | Good. Ed25519, SHA-256, replay and downgrade protection, pre-update backup, failure recovery, rollback. Exercised for real three times (2.2.0→2.2.1, 2.2.1→2.3.0, 2.3.0→2.3.1). |

### A3. Suggestions rejected (not worth the complexity)
- **Formal monthly closing / period locking.** Covered above.
- **Incremental or deduplicated backups.** They would break self-contained transfer files.
- **Automatic test-restore after every backup.** Doubles backup time. Each backup is already verified when written; Verify is available on demand.
- **Custom date-picker component.** A Windows setting fixes it with no risk.
- **Live in-app camera.** Needs HTTPS on the LAN; the current file-capture camera already works well for you.
- **Embedding receipts in PDFs.** You asked for it not to be the default; separate receipt ZIP export already exists.
- ERP, sync, multi-user, AI, cloud: out of scope, as you asked.

### A4. Still needs your real Windows PC / phone
- **Date fields** show DD/MM/YYYY after changing the Windows Short date (above). Please confirm once.
- **Edge window behaviour and DPI scaling.** Can't run under Wine.
- **Unsaved-entry recovery after a real PC restart.** Tested with a window reload; the data is kept in the app's Edge profile, which persists.
- **Day-change refresh** at a real midnight / month-end (logic tested by simulating the date).
- **Google Drive upload completion.** The app never claims it.

---

## Stage B — Prioritised plan (what was decided)

| Feature / area | Current status (2.3.0) | Evidence | Recommendation | Priority | Risk |
|---|---|---|---|---|---|
| Repeated Enter / Ctrl+Enter | **Duplicates saved** | Reproduced: 4/4 paths gave 2 rows | In-flight guard | **P0** ✔ done | Very low |
| Default date across midnight | Yesterday's date reused | `defaultDate()` | Same-day only | **P0** ✔ done | Very low |
| Day / month change refresh | Stale until navigation | No handler | Refresh when idle | P1 ✔ done | Low |
| Unsaved entry lost on dismiss / restart | Lost | `closeSheet` had no hook | Light local draft | P1 ✔ done | Low |
| Manual duplicate hint | None | `store` / `app.py` | Non-blocking notice + Undo | P1 ✔ done | Low |
| Past-month reports | Custom range needed | `PERIODS` | List earlier months | P1 ✔ done | Very low |
| PC photo compression default | Originals re-encoded by default | `attach.js` `compress:true` | Phone on, PC off; Replace keeps the original | P1 ✔ done | Very low |
| Toast width | Half-width, cramped on phones | `.toasts` CSS | Full width | P1 ✔ done | Very low |
| Backup Verify | Not available on demand | — | Non-destructive test restore | P2 ✔ done (small) | Low |
| Backup folder usage | Not shown | — | Count + size per destination; Keep 5/20 | P2 ✔ done | Very low |
| Decimal rounding notice | Silent | `parseAmount` | One-line hint | P2 ✔ done | None |
| Date-field format | Follows Windows region | Verified | **Windows setting**, no code | Skip (instructions) | None |
| Monthly closing | Not present | — | Not recommended | Skip | — |
| Receipts of permanently deleted entries | Kept | `attachments.maintenance` | Keep (safe) | Skip | — |
| Everything else in A2 marked *Good* | Working | Tests | No change | Skip | — |

## Stage C — Implementation and tests actually run (10 Nov 2026)

| Suite | Result | Log (`packaging/test-results/`) |
|---|---|---|
| **Windows: 2.3.0 (your installer) → 2.3.1 via Check for Updates (real UI, signed folder)** | **12 / 12 passed** | `wine_v231_update_from_230_via_ui.log` |
| ↳ This includes: receipts byte-identical, entries, preferences and backup settings kept, Excel identical, pre-update backup with receipts, Verify in the exe, duplicate-save fix in the exe (4/4 paths), "up to date" afterwards | | |
| Windows: fresh 2.3.1 over a v1 database | **26 / 26 passed** | `wine_v231_fresh_install_v1_data.log` |
| Backend (55 existing + 3 new) | **58 / 58 passed** | `backend_unittest_v231.log` |
| UI: 2.3.1 refinements (desktop + phone) | **22 / 22 passed** | `ui_v231_refinements.log` |
| UI: attachments desktop / phone | **16 / 16**, **17 / 17** | `ui_attachments_*_v231.log` |
| UI: 2.1 regression | **29 / 29** (4 runs in a row) | `ui_regression_v231.log` |
| UI: 2.2 features | **8 / 8** | `ui_v22_features_v231.log` |
| Accessibility | **0 violations** | `axe_v231.log` |

One test fix: the 2.1 regression test sometimes read the auto-filled voucher number a few milliseconds before the app filled it in, so it failed intermittently. The **app was correct**; the test now waits for the value.

No database migration (data format stays 4). The backup format is unchanged. Hotkeys and layouts are unchanged.

## Stage D — Release recommendation
**Release 2.3.1.** Reason: it fixes two financial-correctness defects (duplicate saves, wrong date after midnight) that you would eventually hit in daily use and at month-end, with small, well-tested changes.
- The signed update is prepared: manifest sequence 4, listing 2.3.1 and 2.3.0, with 2.2.1 withdrawn.
- It is signed with your existing key, which is not included anywhere in the package.
- The build, tests, compatibility checks and signature verification were all completed (above).

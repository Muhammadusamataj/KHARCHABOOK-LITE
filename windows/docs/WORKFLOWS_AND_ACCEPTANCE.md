# Current approved master workflows (2.5.0 candidate)

- Import: choose worksheet and explicit date interpretation when needed; inspect raw/interpreted dates; Already Exists is excluded, Possible Duplicate requires review, Invalid cannot commit. Blank-date carry is explicit and reviewed. Commit revalidates. Repeated request is idempotent. Opening changes require separate confirmation. Undo Import refuses to overwrite subsequent edits.
- Bulk Delete: calculation selection → separate Delete Selected → exact single-register preview → explicit confirmation. Cancel changes nothing. Whole operation can be undone in persistent History; originals/receipt identities retained.
- Print Bills: Reports → Bills or Project Report + Bills, or selected-entry Print Bills. Preview original index/warnings, download/open & print. Missing/corrupt references remain visible; repeated references are counted explicitly. Export never writes financial records or originals.
- Project File: register menu → voucher bills/supporting papers. Upload existing formats, optionally link a same-project expense, or reuse a receipt without another physical upload. Metadata search; original viewer/download; selected supporting papers in Final Handover. Removal retains originals and History. Supporting papers never create expense rows.
- Final Handover: existing overview/category totals, all-month summary, detailed statement, voucher index and available bills, separate selected supporting index/papers and explicit missing/excluded counts. Financial totals come from ledger, opening separate; no invented profit/revenue.
- Candidate acceptance evidence and genuine release blockers: QUALITY_TRACKER.md and MASTER_QUALITY_HANDOFF.md. Real hardware/actual signed upgrade still required; no release approved.

---

# Real workflows and regression acceptance criteria

**Purpose:** concise, reproducible owner-oriented behavior tests; do not turn examples into hard-coded keywords or seeded live transactions. Use disposable test data, never the owner's real register.

| Workflow | Expected result / protection |
|---|---|
| Enter a normal project expense | Save quickly; description suggestions, category, date, voucher, Qty/rate and Save & New operate as implemented. No double-save with repeated Enter/Ctrl+Enter. |
| Multi-line voucher | Multiple purchases can deliberately share one voucher number. Paper original marked V# is filed physically in sequence; digital V# must be stable. |
| Find physical invoice | Search Voucher No. and open the right expense and attached scan. Sorting/filtering/date edit never changes the V#. |
| Search Gera across dates | `gera` matches all relevant rows in the selected register; footer shows count and **full matching total**, including undrawn older rows. |
| Search spelling variants | User explicitly types `gera, gaira` or uses `|` to search alternatives. The app does **not** silently treat every spelling as the same material. |
| Brick, chunnai, cement, labour | Search uses existing description, voucher, category/subcategory and amount behavior. Show all matching expenses and total. Avoid accidental substring matches where filters would mislead; verify results. |
| Amount query | `72,500` is one numeric amount, not two comma-separated search tokens; verify exact matches. |
| Six arbitrary amounts | Desktop numeric cell drag, Ctrl/Shift clicks, and keyboard selection give immediate count, Sum, Average, Min/Max and copy where implemented; selection does not edit rows. |
| Filtered vs manually selected | Neutral footer represents **all filtered matches**; selection bar represents manually chosen cells. Never confuse one with the other. |
| Debit/credit and balance | Expenses count positive in signed analysis, adjustments negative; never sum running-balance cells as expenditure. |
| Quantity across purchases | Sum only compatible units; display different units separately; don't invent qty/rate for legacy `Qty 1` without rate/unit. |
| Reports and export | Full Plot and General Excel exports preserve original columns/format. Filtered search/date exports include only matches; period export correctly brings forward earlier balance and closes at verified total. |
| Mobile same Wi-Fi | Phone sign-in, search totals, long-press selection, older rows via Show earlier, receipt upload/view and editing work without public cloud. |
| Receipt attachment and transfer | PDF/photo survives restart and safe backup/restore/merge with correct expense link, integrity validation and no duplicated file storage. |
| Date rollover and previous entries | App left open overnight must not default tomorrow's expense to yesterday. Same-day date-edit sorting aligns with backend running-balance order. |
| Backup verification | Existing `.kbackup` verify does isolated restore; original database stays unchanged. Backup to Drive folder is not proof of remote upload completion. |
| Update via local folder | Extract Signed Update ZIP, select the `KharchaBook Updates` folder in Settings > Software Updates, Check for Updates, Install, Restart. Existing data/receipts/settings preserved. |

## Data-safety rules for all tests
- Prefer temporary SQLite files or copied/sanitized fixture databases; **never run add/delete/update or restore tests against the owner's live database**.
- Independently compute financial totals from raw rows or a known-good spreadsheet evaluator, not solely the new UI code. Include adjustments and earlier-period brought-forward.
- Test phone and desktop UX separately. Automated mobile emulation does **not** establish real-phone camera reliability. Wine installer testing does **not** establish physical Windows Edge/DPI behavior.
- For selection tests, include large filtered result sets beyond the UI render limit (e.g. 10,000 rows / 2,500 matches) and verify selected/filtered totals independently.

## Scope boundary
Do not add supplier-payables, inventory movement, budget-vs-actual, contractors module, formula grid, arbitrary sheet scripting, cloud AI features, or real-time PC sync just because Excel supports them. They require distinct user-approved problems and may belong in Construction Brain instead.

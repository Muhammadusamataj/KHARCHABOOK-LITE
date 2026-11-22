# Shared Bill / Receipt — focused evidence (2026-11-22 UTC)

Scope: 2.7.7 multi-line Voucher items share one original bill/receipt. Metadata-only purchase group in `app_meta` (`purchase_groups_v1`); stable 32-hex group id plus exact member expense ids; one existing content-addressed attachment owned by `group:<gid>`. No schema bump, no new posting, no group-total expense, no Android change, no signing/publish/release/merge.

Source: `github/main@91db0b9` workspace `J:\kb-shared-bill`, branch `feature/shared-bill`. Original worktree `J:\KharchaBook_Dev\windows` was left untouched.

## Disposable environment

- Python/UI homes were fresh empty folders under `J:\KharchaBook_Dev\tmp\shared-bill\...`; `/api/info` was asserted to equal the expected disposable DB before each test.
- Servers: focused UI port 18931, regression UI ports 18932–18934. All were stopped after tests; those ports were verified free.
- Synthetic receipt: `windows/packaging/sandbox/receipt.png` (no real bill). Browser: Edge via `QP_DISPOSABLE=1`, `QP_PLAYWRIGHT=.../playwright/package`, viewport 1280×720 and 480×900, light and dark.

## Results

Static checks (exit 0, no output):

```
python -m py_compile windows/app.py windows/store.py windows/backup.py windows/project_file.py windows/purchase_groups.py windows/bill_book.py windows/tests/test_backend.py windows/tests/test_shared_bill.py
node --check windows/static/attach.js
node --check windows/static/features.js
node --check windows/static/app.js
node --check windows/tests/e2e_shared_bill.cjs
```

Focused Python suites (from `windows/tests`, disposable data):

```
Ran 5 tests in 5.854s — OK        # test_shared_bill
Ran 10 tests in 12.418s — OK      # test_shared_bill + voucher/backup/accounting regression subset
```

The 10-test subset was `test_shared_bill`, `test_backend.T.test_multiline_voucher_and_undo`, `test_v23.V23.test_backup_contains_receipts_and_transfer_to_new_pc_replace`, `test_v23.V23.test_merge_twice_no_duplicate_attachments_and_undo`, `test_v23.V23.test_excel_export_unchanged_with_attachments`, `test_accounting.AccountingLedgers.test_backup_verify_replace_and_merge_preserve_identity_and_receipts`.

Focused Edge test `e2e_shared_bill.cjs` (fresh DB, port 18931):

```
PASS shared bill: validation, preview before save, cancel posts nothing, partial upload retry, one original bill on 3 items, group items + total, 1280/480 light+dark
```

It asserted locally: invalid `.txt` rejected before posting; pending file previewed before Save with “not uploaded yet”; Cancel posts no expense and no group; bad bill after Save leaves exactly 3 item rows and `Rs 105,000` total with a retryable pending bill; same group id on every item and exact member ids; stable SHA-256 served from one original file; group viewer from each item's clip and from Entry Preview lists all 3 items and the group total; a later single expense is not grouped.

Required regression Edge tests, each on its own fresh disposable server/home:

```
PASS easy accounting: Summary default, health card, one-click suggested accounts with confirm, reconciled totals (plot purchase as property), trial balance with/without register entries, register paid-from default, negative cash question cleared by starting balance, entry form paid-from with new bank, dark theme, 480px layout, existing entries unchanged
PASS Edge Accounting UI: stable COA codes, reviewed opening balances with correction, category review, account ledger/export, party master, payment source selector, party ledger and reviewed Merge
PASS template prefills supplier and math within a filtered register; explicit Save posts one expense with its own receipt
PASS saved filter reloads, supplier history spans its register, and preview opens the posted receipt without clearing search
PASS verified backup, original vouchers, source receipt hash and other register stay intact
```

## Screenshots

- `voucher-bill-preview-light-1280.png` — local preview before Save.
- `voucher-form-light-1280.png`, `voucher-form-dark-1280.png`, `voucher-form-light-480.png`, `voucher-form-dark-480.png` — Shared Bill section, grand total and layout.
- `entry-preview-shared-light-1280.png` — Entry Preview shared-bill section.
- `shared-bill-light-1280.png`, `shared-bill-dark-1280.png`, `shared-bill-light-480.png`, `shared-bill-dark-480.png` — viewer with all group items and group total.
- `ledger-shared-bill-light-1280.png` — register shows the shared bill on every related item with the same total.
- `regression-easyaccounting/`, `regression-accounting/`, `regression-daily/` — screenshots emitted by the unchanged regression harnesses.

All screenshots were checked for `scrollWidth - clientWidth <= 2` at the tested widths.

## Safety note

One early launch attempt used a PowerShell variable named `$home`, which is read-only; the assignment failed and the server briefly used the default `C:\Users\abc\KharchaBookLite` home. The process was stopped immediately. Its DB and log modification times remained 2026-11-22 07:45:28Z and 07:44:38Z (before the 07:53Z attempt), confirming no write. Every subsequent run verified `KHARCHABOOK_HOME` and `/api/info` before proceeding. No live data, real bill, installed app, signing key, merge, publish or release was used.

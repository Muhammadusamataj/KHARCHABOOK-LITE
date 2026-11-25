# WIP handover — Add to Shared Bill

**Status:** implementation complete, **verification and PR pending**. Handed over intentionally; do not keep editing this branch here.

**Exact candidate:** `20c316d` (rebased onto `origin/main` `397eda0` = Windows 2.7.15 + Android 1.0.12).
**Branch:** `opencode/shared-bill-add-existing-20261125`.

## Done

- Desktop metadata-only "Add forgotten entry to existing Shared Bill" implementation (entries, vouchers, amounts, journals, payments and original receipt untouched).
- Android parity through additive sealed Windows routes (`sb_list`, `sb_entry`, `sb_preview`, `sb_add`); no local Android group table, no native Java change.
- Four independent-review fixes applied: op-kind + exact payload check on replay, shared register-id validation, Android generation/connection guard, stronger row/receipt/order test assertions.
- Rebase conflict in `android/www/app.css` resolved by keeping **both** the full Android 1.0.12 QP3 block and the Shared Bill CSS block. No version file changed; `1.0.12` update-download generation fix is intact.
- Pre-rebase candidate `3ef87a4` passed: focused Python (17), desktop e2e feature suite, Android integration `27/27`, Edge screens `21/21`, full Python `232 OK (skipped=4)` on the earlier `94a2516` code, static and bundle checks.

## Left (do before any release verdict)

1. **Rerun every gate on the exact rebased candidate `20c316d`** — pre-rebase results do not apply after the rebase:
   - Python: `test_shared_bill_add_existing`, `test_shared_bill`, `test_shared_bill_retro`, payables/unpaid/receipt tests; the full runbook step-2 list; sync subset `test_sync.Sync`, `SyncReadFiles`, `SyncCommittedEdit`, `VoucherAuditOwnership` (never `Relay*`).
   - Edge e2e: `e2e_shared_bill_add_existing` plus all existing e2e, light/dark, 1280 and 480.
   - Android `test/run.mjs` and `test/screens.mjs`.
   - Save logs and exit codes under the evidence folder and commit them.
2. Open a PR into `main` with a short summary, test results and the sync-safety answers:
   - old phone 1.0.12 + new Windows routes: no crash, no entry loss;
   - new phone + old Windows 2.7.15: no crash, no entry loss;
   - retry with same op id never links twice; a different payload under the same op id is rejected;
   - PC stays authority; phone never edits/deletes PC data; receipts and amounts untouched.
3. No version bump, no build/sign/publish, no release verdict — owner / physical-device / accountant gates remain open.

## Notes feature

Not started here and deliberately not mixed into this branch. It needs its own branch off `origin/main`. No notes branch or notes code was created by this session.

## Safety

Disposable data only. Never touch `I:\KharchaBook_Data`, the installed app, the owner's phone or signing keys.

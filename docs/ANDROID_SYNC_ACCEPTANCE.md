# Android 1.0.9 real-phone sync acceptance (pending external verification)

**Status: PENDING — not tested on a real phone, not owner-confirmed.** The owner reassigned all Windows and Android work to **OpenCode** on 2026-11-22 ('kiro ni opencode kry ga sb'). OpenCode now owns Android implementation, sync, build/test/release engineering and acceptance coordination. No Android source/release changes or physical-phone testing are claimed from this documentation update.

## OpenCode-owned Android workstream (new assignment, not completed)

1. Inspect the actual Android 1.0.9 project source, dependencies and reproducible signed/unsigned build process. If source, toolchain, device or credentials are missing, document the exact blocker rather than inventing completion.
2. Compare mobile day-to-day entry, receipt attachment/viewer, voucher, register and sync flows with the currently released Windows 2.7.10; make a scoped gap matrix distinguishing existing Android 1.0.9 capabilities from missing ones. Keep advanced modules deferred unless separately approved.
3. Implement safe Android fixes in isolated branches with disposable databases and test phones/emulators. Preserve the Windows-authoritative sync protocol, authenticated encrypted pairing, replay protection, immutable receipt bytes, operation IDs, exact vouchers and no double journal/expense.
4. Run Android build/unit/instrumented/UI tests and Windows sync regression before preparing a candidate. Ensure retries/offline/second sync do not duplicate any row. Never use live financial data for testing.
5. Use the real-phone checklist below for external owner-device acceptance, record device model, OS, app/build hash, screenshots and before/after counts. Do not call this step PASS until actually run.
6. Keep existing PR #74 open/unreleased. The Android deliverable must not silently incorporate the held Windows feature; respect Windows/Android release runbooks and signing gates.
## Verified baseline (source/release evidence only)

- Windows **2.7.10** is published (signed sequence **37**, data format **12**, tag
  `windows-v2.7.10`) and **owner-confirmed for installation and daily use only**
  (owner: "Haan, confirm hai"). No claim about phone sync follows from that answer.
- Android **1.0.9** assets were carried **byte-for-byte** in the 2.7.10 release and in the
  earlier 2.7.8/2.7.9 releases (`verify_public_release.py` PASS). The APK itself is unchanged.
- PR #74 (unpaid supplier-bill receipt) is **tested but open/unreleased**; it is not part of
  any installed build. Do not include PR #74 behaviour in this acceptance run.
- All tests below are Windows-side disposable-data tests. None of them substitutes for a
  real-phone run.

## Checklist for OpenCode / owner (tick only with recorded evidence)

1. [ ] Use only the official release asset for Android 1.0.9; record its version/hash and the
   phone model + OS version. Do not sideload an unknown build.
2. [ ] Pair/sync with Windows 2.7.10 using the **existing** sync flow and existing credentials;
   no new server, account or schema is introduced for this check.
3. [ ] Make one simple Windows entry (Date, Description, Amount + voucher/receipt if normally
   used). Sync on the phone. Verify the phone shows exactly what 1.0.9 already supports, with
   the same date, description, amount and voucher, and **no duplicate row**.
4. [ ] If the 1.0.9 workflow supports creating/editing on the phone, make one entry there,
   sync back to Windows, and verify **one** register row with the original voucher/date and
   **no extra expense, bill, payment or journal posting** in Windows Accounts.
5. [ ] Run sync a second time with no new data: no duplicate rows, no changed totals, no
   receipt duplication and no new review flags. Record before/after counts.
6. [ ] Compare any read-only phone summary that 1.0.9 actually exposes against the corresponding
   Windows 2.7.10 summary for the same register/period. Unresolved "paid from",
   classification or opening-balance review items must stay visible as unresolved — never
   silently resolved on the phone.
7. [ ] Trigger a normal failure/retry path (offline then online, or interrupted sync as
   supported by the existing flow). After recovery, IDs, dates, vouchers, amounts and receipt
   hashes must still match Windows; no invented or dropped fact.
8. [ ] Save evidence: screenshots, before/after counts, any error text, and the exact commands
   or UI steps. Append a dated entry to `PROGRESS.md` with the result.

## Stop rules

- Any duplicate posting, missing/altered receipt hash, changed original ID/date/voucher,
  invented cash/bank/payment fact, or silently resolved review item → **stop**, report the
  exact mismatch, and do not mark acceptance PASS.
- Do not relabel this checklist as passed from Windows tests, Sandbox tests or owner
  confirmation of installation/daily use. Only a recorded real-phone run can do that.
- Tax and multi-currency remain owner-deferred (`T-No`, `M-No`); PR #74 remains unreleased.
  Neither is in scope here.

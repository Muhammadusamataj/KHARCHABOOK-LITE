# Android 1.0.10 real-phone sync acceptance (partial device evidence; full checklist pending)

**Status: PARTIAL — signed update + read-only/controlled sync verified on the Vivo on 2026-11-23; full bidirectional/retry acceptance PENDING.** This is not a full PASS and not an owner confirmation of the whole checklist. Owner reassigned all Windows and Android work to **OpenCode** on 2026-11-22 (`kiro ni opencode kry ga sb`); OpenCode owns implementation, build/test/release engineering and acceptance coordination.

## Completed on the Vivo (2026-11-23, partial acceptance only)

- Official release rechecked: `android-v1.0.10` is latest, `draft=false`, `prerelease=false`, 7 assets. APK `com.kharchabook.lite` **1.0.10 / code 110**, SHA-256 `5554c01e8fb6b302ef232f77cc0f410e1f97ae3316da032c2f5b19199d7bf72f`, production certificate `85779dc7…` unchanged. `lastUpdateTime=2026-11-23 21:43:59` (was 1.0.9 / 109).
- The app's own `Check GitHub` verified the signature and offered 1.0.10. Mobile-data OTA was ~4 KB/s, so with owner approval the exact official release files were packed into a minimal ZIP (SHA-256 `b21be7de8985aacf60088a0d17ebb4c0fdd436fcfe64a605ba7b4bef8a51f0cb`) and selected through **Choose update file**. Android PackageInstaller completed the install. **No `adb install`, no uninstall/clear-data/reset/forced re-pair.**
- Pairing `Usama-Taj` intact; "Synced to Windows / Last sync just now". `Kotla / Home Expenses Rs 1,067,390` with 27 entries; Plot 883 39 entries / Rs 26,022,050.
- One controlled Windows entry (`Drawaing Approval Fee Rs 285,000`) synced into Plot 333M, now 3 entries / Rs 17,990,049. No fake row or invented posting. Existing V1 voucher numbers, `Receipts & documents / View Windows receipts`, feed preference and all four Issue #79 read-only screens (Mera Hisaab, Udhaar, Party Ledger, Project Summary) still present; 0 pending/failed/need-review.
- Evidence: issue #83 comments `7106654261`, `7107688391`; `QA/Windows-2.7.11-Candidate/RELEASE_EXECUTION_2026-11-23.md`. The exact phone model and OS version were not captured in that evidence and must be recorded in the full owner-run pass.

## Verified baseline (current source/release evidence)

- Windows **2.7.11** is published (signed sequence **38**, data format **12**, tag `windows-v2.7.11`) and device-verified by OpenCode after an owner-authorized in-place production install. The older 2.7.10 "owner-confirmed for install + daily use only" statement is historical and does not itself prove phone sync.
- Android **1.0.10** is published (`android-v1.0.10`, sequence **11**) and installed in place on the Vivo as described above. Older 1.0.9 evidence is historical.
- PR #74 (unpaid supplier-bill receipt) is **tested but open/unreleased** on explicit owner hold; it is not part of the installed build. Do not include PR #74 behaviour in this acceptance run.
- Windows-side disposable tests and Sandbox upgrades do **not** substitute for the remaining real-phone checklist items.

## Checklist (tick only with recorded evidence)

1. [x] Use only the official release asset for Android 1.0.10; version and APK SHA-256 recorded above. [ ] Record the exact phone model + OS version in the owner-run pass.
2. [x] Pair/sync with Windows 2.7.11 using the **existing** sync flow and existing credentials; no new server, account or schema was introduced. Pairing `Usama-Taj` remained intact.
3. [x] One simple Windows entry (`Drawaing Approval Fee Rs 285,000`) synced to the phone with the same date/description/amount and no duplicate row; Plot 333M now has 3 entries and Rs 17,990,049 total.
4. [ ] Make one entry on the phone (if the 1.0.10 workflow supports it), sync back to Windows, and verify **one** register row with the original voucher/date and **no extra expense, bill, payment or journal posting** in Windows Accounts.
5. [ ] Run sync a second time with no new data: no duplicate rows, no changed totals, no receipt duplication and no new review flags. Record before/after counts.
6. [ ] Side-by-side compare all four read-only phone summaries against the corresponding Windows 2.7.11 summaries for the same register/period. Device totals are recorded above, but the formal Windows-vs-phone comparison is still pending. Unresolved "paid from", classification or opening-balance review items must stay visible as unresolved — never silently resolved on the phone.
7. [ ] Trigger a normal failure/retry path (offline then online, or interrupted sync as supported by the existing flow). After recovery, IDs, dates, vouchers, amounts and receipt hashes must still match Windows; no invented or dropped fact.
8. [x] Save evidence for the partial run: issue #83 comments, release execution report and the exact app/UI steps used. The full PASS must append a dated entry to `PROGRESS.md` with screenshots, before/after counts and any error text.

## Stop rules

- Any duplicate posting, missing/altered receipt hash, changed original ID/date/voucher, invented cash/bank/payment fact, or silently resolved review item → **stop**, report the exact mismatch, and do not mark acceptance PASS.
- Do not relabel this checklist as fully passed from the partial device check, Windows tests, Sandbox tests or owner confirmation of installation/daily use. Only a recorded run of items 4–7 can do that.
- Tax and multi-currency remain owner-deferred (`T-No`, `M-No`); PR #74 remains unreleased. Neither is in scope here.

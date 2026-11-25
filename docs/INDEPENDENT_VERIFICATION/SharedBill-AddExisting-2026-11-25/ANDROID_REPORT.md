# Add to Shared Bill — Android parity verification

**Branch:** `opencode/shared-bill-add-existing-20261125`
**Desktop implementation:** VERIFIED earlier on exact candidate `15c906e`; release NO_GO.
**Android implementation candidate:** exact code commit `94a25169a3de1ddf6db7758eeb51c08c6727dad1`.
**Verdict:** Android automated implementation gates PASS on `94a2516`. **Android release acceptance is NO_GO** until the owner completes `PHONE_ACCEPTANCE.md` on the paired physical phone and the remaining owner/accountant gates close.

## What was added

Desktop was finished first, as instructed. The owner then asked for both platforms in the same branch, so this commit adds Android parity without changing any desktop UI file.

| File | Change |
| --- | --- |
| `windows/sync.py` | Four additive sealed routes: `sb_list`, `sb_entry`, `sb_preview`, `sb_add`. All validation stays in `purchase_groups`; the write uses `sync_ops` op-id replay protection. |
| `android/src/core/sync.js` | Thin wrappers for the four routes; one op id is generated per Confirm. |
| `android/src/main.js` | On a confirmed, queued-free entry: picker → exact Windows preview → Confirm. No local group data. |
| `android/www/app.css` | Small read-only picker/preview styles. |
| `android/test/run.mjs` | Real-server sync test for sealed list/preview/add, exact total, replay and unchanged Windows rows. |
| `android/test/screens.mjs` | Real Edge UI test for picker, exact preview, no double count and unchanged rows/vouchers/amounts. |

`android/www/app.js` was regenerated from source with esbuild (1,436,955 bytes) but is gitignored and was not committed. No native Java, version, versionCode, keystore, signing key, signed APK, update feed, live data, installed app or original receipt was changed.

## Hard invariants checked

- Windows owns group metadata, validation, preview and the write. The phone holds no local group table.
- The action appears only for a confirmed entry with no queued local edit.
- The preview comes from the same `purchase_groups.preview_add()` used by desktop.
- Register rows, vouchers, amounts, journals and the original group receipt are unchanged.
- A retry with the same op id returns the stored result with `replayed: true`; no duplicate member or second history event.
- A preview or failed validation writes nothing.
- Bill-less groups and the desktop flow remain supported.

## Gates on exact code candidate `94a2516`

| Gate | Result | Durable evidence |
| --- | --- | --- |
| Static: `py_compile`, `node --check`, `git diff --check`, secret scan | PASS | `evidence/candidate-static.log`, `.exit` |
| esbuild production bundle | PASS, 1,436,955 bytes | `evidence/android-bundle-final.log`, `evidence/android-candidate-bundle.exit` |
| Focused desktop Edge e2e (`e2e_shared_bill_add_existing.cjs`) | PASS | `evidence/android-candidate-e2e-add-existing.log`, `.exit` |
| Android real-server integration suite | **27/27 PASS** | `evidence/candidate-android-run.log`, `.exit` |
| Android Edge screen suite | **21/21 PASS** | `evidence/candidate-android-screens.log`, `.exit` |
| All Python modules except `test_sync` | **232 tests, OK (skipped=4), exit 0** | `evidence/android-candidate-python-all-rerun.log`, `.exit` |
| `test_sync` | **41 tests, OK, exit 0** | `evidence/android-candidate-python-sync-rerun.log`, `.exit` |
| Accounting audit | **23 pass / 0 fail, exit 0** | `evidence/android-candidate-audit-full.log`, `.exit` |
| Accounting follow-up | PASS, exit 0 | `evidence/android-candidate-audit-followup.log`, `.exit` |
| Tracker validator | PASS: 448 nano tasks, 112 milestones, 6 phases | `evidence/android-candidate-tracker-validator.log`, `.exit` |
| Tracker status reconciliation | PASS: 448 rows, 414 VERIFIED, 34 BLOCKED_OWNER, 0 TODO | `evidence/android-candidate-tracker-count.log`, `.exit` |

The generic desktop Edge suites were passed on the earlier desktop candidate `15c906e`. This commit does not change any desktop UI/static file; the only Windows change is the additive sealed sync routes, covered here by `test_sync`, the focused Edge e2e and the Android integration suite. No transient failure was counted as a product failure. All runs used disposable homes, logs and paired test devices simulated by the harness; no live books were touched.

## Blocker separation

- **Physical-device-only:** the owner must run `PHONE_ACCEPTANCE.md` on the paired phone, including Back/gesture, camera/receipt and in-place navigation behavior. This is 9 tracker rows in `PHONE_CHECKLIST.txt`; none is marked VERIFIED here.
- **Owner-only:** install/use feedback for the exact final builds, 21 tracker rows (8 install/update, 12 exact-build use/feedback, 1 timing session), and administrative closure of superseded PRs #2–#18 / GitHub billing limits if Actions CI is wanted.
- **Accountant-only:** real private books review, 4 tracker rows; no real book was opened or reviewed.
- `P04-M06-N01` remains `BLOCKED_OWNER` in `MASTER_TASK_TRACKER.csv`. The owner approved the presentation before code, but the tracker row also requires real use feedback; it is deliberately not flipped to VERIFIED.

## Final decision

Implementation parity is complete and all automated gates above passed on `94a2516`. Release remains **NO_GO** until the physical phone, owner and accountant gates close on a final build. No release was requested or performed in this branch.

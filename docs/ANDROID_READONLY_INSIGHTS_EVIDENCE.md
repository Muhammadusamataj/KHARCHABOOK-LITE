# Issue #79 — Android read-only financial insights: implementation evidence

**Status at the time of this evidence (2026-11-22): development-complete on isolated branches, tested with disposable data, UNRELEASED.**
Ye us waqt ki production verification, owner confirmation ya released APK ka claim nahi hai. PR #74 OPEN/UNRELEASED
raha; us document ke time koi merge, signing, publish, release, production install ya live data change nahi hua.

> **Later release reconciliation (2026-11-24):** the code described below was subsequently merged via PRs #80/#81/#82 and released as Windows **2.7.11** (seq 38) and Android **1.0.10** (code 110, seq 11). The Vivo was upgraded in place through the app's signed GitHub update flow; the four screens and one controlled Windows→phone sync entry were verified on-device (issue #83 comments `7106654261`, `7107688391`). The 1.0.9/OPEN-PR lines below are preserved as dated development history, not current status. PR #74 remains OPEN/HOLD.

## Kya bana (phone par kya nazar aayega)

Home par naya **WINDOWS HISAB → Financial views** section hai, chaar read-only tiles ke saath:

1. **Mera Hisaab** — Windows-verified total expenses, counted total/difference, spending heads,
   income, unclassified/payment-source review counts, Cash/Bank list with `needs_review` handling,
   aur optional From/To period report.
2. **Udhaar** — supplier-wise bill, paid, remaining, unpaid/partial/paid status; archived ya
   needs-review bills ka paid/remaining `Not known` dikhaata hai, guess nahi karta.
3. **Party Ledger** — reviewed suppliers ki list, search, supplier detail me bill/payment rows with
   original date, voucher/reference, kind, posted/derived aur running balance; voucher search aur
   type filter.
4. **Project Summary** — project-wise expenses/income/net/advances, category chips, review flags,
   From/To filter.

Har screen par `READ ONLY`, `Windows data <date>`, `Last synced <ago>` aur provenance notice hai.
Fresh sync par `Read-only Windows snapshot`; offline/failed refresh par `Offline / no fresh Windows
answer` warning ke saath last verified figures dikhte hain. Koi Save/Settle/Pay/Post/Edit/Delete
control in screens me nahi hai; global Add tab in screens par disabled hai.

## Architecture (single source of truth)

- `windows/sync.py:323` — naya sealed route `insights_snapshot` existing authenticated `/api/sync`
  bridge par; `PROTOCOL=1` unchanged, pairing/counter/AAD/nonce security unchanged.
- `windows/sync.py:39`, `:325-331` — bounded response (`MAX_INSIGHTS_BYTES=2_500_000`) aur paired-device
  call. Unpaired device `401 unknown_device` paya (test below).
- `windows/insights_snapshot.py:46` `hisab()`, `:100` `udhaar()`, `:132` `parties()`, `:161`
  `party_detail()`, `:187` `projects()`, `:212` `build()`. Sirf existing Windows modules compose
  hote hain: `easyaccounting`, `payables`, `accounting`, `cashbank`, `projectreport`. Koi naya
  accounting engine, table, column ya write endpoint nahi.
- `android/src/core/insights.js:33` `refreshSnapshot()`, `:42` `readSnapshot()`, `:56`
  `refreshAllSnapshots()`, `:65` `hasSnapshot()` — sealed snapshot ko existing `meta` me cache karta
  hai; `last_synced`, `stale`, `offline`, `too_old` flags. Phone par financial computation nahi.
- `android/src/main.js:36-39` — successful `syncNow()` ke baad four snapshots refresh; `:123-128`
  Home tiles; `:158` stale/offline-aware loader; `:164` provenance shell; `:182` refresh handler;
  `:202`, `:242`, `:265`, `:310` chaar screens.
- `android/www/app.css:386-405` — mobile grid, hero, period controls, 360px breakpoint; existing
  light/dark CSS variables reuse hote hain.

Backward compatibility: purana Android 1.0.9 nayi route call hi nahi karta; `PROTOCOL=1` aur
`ROW_FIELDS` parity wire drift-guard test me assert hain. Route na rakhne wala purana Windows PC
`unknown_route` bhejta hai — phone last verified figures rakhta hai, unhe stale label karta hai aur
koi guessed number nahi banata (`android/test/run.mjs` me regression).

Unknown facts: `payables` ke non-verified/archived bills me `paid`/`remaining` `null` bheja jata hai;
Cash/Bank accounts par `needs_review` preserved; `easyaccounting` ke review checks `flags` me aate
hain; `projectreport` ke `review_required`/`unclassified` phone par dikhaye jate hain. Missing
opening balance ya payment source ko zero ya cash nahi banaya jata.

## Tests (sab disposable data ke saath)

| Suite | Result | Evidence |
|---|---|---|
| Windows focused snapshot contract | **4/4 OK** | `windows/tests/test_insights_snapshot.py`: sealed wire leakage, paid/remaining `30000/12000/18000`, period filter matches Windows `project-report`, unpaired device rejected, unknown view/missing party refused, no register/schema/history mutation. |
| Windows full Python suite | **233 OK / 4 skipped** | `python -m unittest discover -s windows/tests -v` (4 legacy V1 tests skipped: original source unavailable). |
| Android logic + sync integration | **ALL 26 PASSED** | `node test/run.mjs python <windows>` includes `issue 79: sealed Windows snapshots, offline stale cache and no local mutation` and `issue 79: old Windows without the insights route keeps verified figures and never guesses` (old-PC `unknown_route` returns stale cached figures, empty/unknown result when nothing cached, no overwrite of good snapshots). |
| Android real-browser UI | **ALL 20 PASSED** | `node test/screens.mjs python <windows> <playwright>` with headless Edge, including `issue #79: read-only Mera Hisaab, Udhaar, Party Ledger and Project Summary from Windows facts`. |
| Syntax/bundle | `node --check` OK, `npm run bundle` OK | `www/app.js` regenerated from source. |
| Compile verification (unsigned) | `npm run sync` + `gradlew assembleDebug` — **BUILD SUCCESSFUL** | JDK 21 (Temurin 21.0.13.1) / SDK 36; unsigned `app-debug.apk` SHA-256 `4A77B98546CB090D47C7A415030B56207EBC86A895F55B6494F5E14BAF227F26` at integrated tip `d44e2d4` (clean rebuild produced the identical hash — reproducible). Earlier pre-integration check: `AF498AF7A7B7B117B88CE34AC83E3476CFE6D4CF4DCEFF0F1B51726A1CF46103`. Reproduce with `JAVA_HOME=<jdk21> ANDROID_HOME=<sdk> ./android/gradlew.bat -p android clean assembleDebug --offline`. Compile check only — never installed, signed or released. |

UI test assertions cover: exact Windows totals, supplier name/voucher/paid/remaining, party search
and voucher/type filters, project totals, period filters, no posting controls, offline stale banner
with retained figures, recovery to fresh snapshot, and unchanged Windows register after every view.

### Working UI screenshots

Captured from the real app UI in headless Edge (disposable Windows data, 392px phone viewport),
light + dark, full page: `docs/evidence/issue-79/`.

| Screen | Light | Dark |
|---|---|---|
| Home financial tiles | `01-home-financial-views-light.png` | `01-home-financial-views-dark.png` |
| Mera Hisaab | `02-mera-hisab-light.png` | `02-mera-hisab-dark.png` |
| Mera Hisaab period | `03-mera-hisab-period-light.png` | `03-mera-hisab-period-dark.png` |
| Udhaar | `04-udhaar-light.png` | `04-udhaar-dark.png` |
| Party Ledger list | `05-party-ledger-list-light.png` | `05-party-ledger-list-dark.png` |
| Party Ledger detail | `06-party-ledger-detail-light.png` | `06-party-ledger-detail-dark.png` |
| Project Summary | `07-project-summary-light.png` | `07-project-summary-dark.png` |
| Project Summary period | `08-project-summary-period-light.png` | `08-project-summary-period-dark.png` |
| Offline stale snapshot | `09-projects-offline-stale-light.png` | `09-projects-offline-stale-dark.png` |

Reproduce: set `KB_ANDROID_INSIGHT_CAPTURE_DIR=<dir>` and run the `screens.mjs` command above.

## Physical Vivo device test — PASS (2026-11-23)

Owner approval: issue #79 comment `issuecomment-7083887195` (isolated Vivo USB test ONLY).

- Device: vivo `V2427`, Android 16 / SDK 36, serial `10FF3H02QE0004Y`; one USB device attached.
- Test package only: `com.kharchabook.lite.pairingtest` (debug, versionCode 109 / 1.0.9),
  APK SHA-256 `1C89AA8FC1279EC8DCD9672EBD6569559F1EA7B723C72726169B314CE91E9B6A`.
  It was installed, cleared and reinstalled; the production `com.kharchabook.lite` was never
  launched, cleared, re-paired, synced or modified.
- Backend: fresh disposable `KHARCHABOOK_HOME` (`kb-device-insights-9cam7mc8`) running the real
  Windows `opencode/windows-readonly-insights` source at `7eb1b29` (app 2.7.10), port 50780,
  reached by `adb reverse tcp:50780 tcp:50780`. Data: two synthetic sites (Rs 30,000 + Rs 25,000),
  5 vouchered expenses (Rs 55,000 total) and two supplier bills (Rs 12,000 + Rs 8,000).
- Real phone Capacitor SQLite/Filesystem/HTTP plugins ran the app. WebView devtools were used only
  to inject the existing test hook, emulate `prefers-color-scheme`, and capture screenshots. No
  phone display/theme setting was changed.

**Device results (all on the physical Vivo, not an emulator)**

| Check | Result |
| --- | --- |
| ADB identity + test-only install | PASS |
| Fresh server pair + sealed snapshot refresh | PASS (4/4 snapshot keys) |
| Hisab, Udhaar, Party Ledger, Project Summary checks | **26/26 PASS** |
| Offline stale banner + last verified figures; recovery after reconnect | **4/4 + 3/3 PASS** |
| Light/dark screenshots for all four screens | 8 PNGs in `docs/evidence/issue-79/device/` |
| Headless UI regression (after fix) | 20/20 PASS |
| Android integration suite (after fix) | 26/26 PASS |
| Windows focused / full suite (unchanged Windows code) | 4/4; 233 OK / 4 skipped |

Exact figures seen on the phone: Hisab Rs 55,000 total, counted Rs 55,000, difference Rs 0,
5 review entries with sealed `server_id` and `PROTOCOL=1`; Udhaar Rs 20,000 remaining, two bills
with original references `BILL-79-0` / `BILL-79-1`; Party Ledger two suppliers, working supplier
search, voucher `BILL-79-0`, original date `11/11/2026`, voucher search and type filter; Project
Summary two sites with Windows' `Rs 30,000` / `Rs 25,000` unclassified review figures. Applying a
period filter fetched a fresh Windows period report (zero for 01–02 Nov 2026) instead of guessing.

**Bug found and fixed during device testing:** applying a period filter on Hisab/Project Summary
rendered an empty screen because the period-specific snapshot key was never fetched. Fixed in
`android/src/main.js` (`missingPeriod` → on-demand Windows fetch), and the headless regression now
proves that **Apply alone** loads the report (no manual Refresh). APK rebuilt, reinstalled and the
whole device run above was repeated from a fresh server and clean test-app state.

**Boundaries:** production APK hash `f287564afaeb0fc7679a5e76ec0bbc0cab4fa5ac35e66519d80d55b533562067`
was re-read before and after the run and is unchanged. No production sync, signing, merge, publish
or release. PR #74 untouched. Camera/QR scanner was not exercised; accountant review of real books
and owner-deferred tax/multi-currency decisions remain pending.

## Branch/PR state

- Windows: `opencode/windows-readonly-insights` commit `7eb1b29` pushed; new route + focused tests.
- Android: `opencode/android-readonly-insights` pushed; cache layer, four screens, tests, evidence,
  device results and the period-filter fix.
- Android review PR: https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/81 (base
  `opencode/android-1.0.9-audit`), OPEN/UNMERGED. Windows review PR: #80, OPEN/UNMERGED.
- Docs: `docs/android-ownership-20261122` pushed.
- PR #74: untouched, OPEN/UNRELEASED.

## Genuine limitations

- Physical-device testing is now complete for the four new read-only screens with **disposable**
  data only. Production Android pairing/sync remains owner-HOLD and was not exercised.
- Only an **unsigned debug test package** was installed for verification; it is not a release
  artifact. No signing, publish or release was done.
- Professional accountant review of real books is still pending; simulated review flags are not
  approval. Tax and multi-currency remain owner-deferred (`T-No`, `M-No`).
- Existing Android 1.0.9 released APK remains byte-for-byte unchanged.

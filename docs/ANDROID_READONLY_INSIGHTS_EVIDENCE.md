# Issue #79 — Android read-only financial insights: implementation evidence

**Status: development-complete on isolated branches, tested with disposable data, UNRELEASED.**
Ye production verification, owner confirmation ya released APK ka claim nahi hai. PR #74 OPEN/UNRELEASED
raha; koi merge, signing, publish, release, production install ya live data change nahi hua.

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
| Compile verification (unsigned) | `npm run sync` + `gradlew assembleDebug` — **BUILD SUCCESSFUL** | JDK 21 / SDK 36; unsigned `app-debug.apk` SHA-256 `AF498AF7A7B7B117B88CE34AC83E3476CFE6D4CF4DCEFF0F1B51726A1CF46103`. Compile check only — never installed, signed or released. |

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

## Branch/PR state

- Windows: `opencode/windows-readonly-insights` commit `7eb1b29` pushed; new route + focused tests.
- Android: `opencode/android-readonly-insights` pushed (current HEAD on that branch); cache layer, four screens, tests, evidence and docs.
- Docs: `docs/android-ownership-20261122` commit `3624a40` pushed.
- PR #74: untouched, OPEN/UNRELEASED.

## Genuine limitations

- New screens were verified in headless Edge against real Windows server code, **not** on the
  physical Vivo for this feature. Production Android pairing/sync remains owner-HOLD.
- Only an **unsigned debug APK** was compiled for these changes (compile verification); it was never installed, signed or released. No publish or release.
- Professional accountant review of real books is still pending; simulated review flags are not
  approval. Tax and multi-currency remain owner-deferred (`T-No`, `M-No`).
- Existing Android 1.0.9 released APK remains byte-for-byte unchanged.

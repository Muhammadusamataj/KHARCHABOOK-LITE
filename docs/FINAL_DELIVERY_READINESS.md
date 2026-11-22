# KHARCHABOOK LITE — FINAL AUTONOMOUS DELIVERY READINESS (Roman Urdu)

**Status: SAFE ENGINEERING WORK COMPLETE.** Koi merge, signing, installation, publish ya release nahi kiya gaya. Sab PR OPEN / UNMERGED hain. Ye document owner ko agle session me bina dobara development shuru kiye approve karne ke liye hai.

**Date:** 23 Nov 2026 · **Repo:** `Muhammadusamataj/KHARCHABOOK-LITE`

---

## 1. Windows development status — READY (review-only)

- Issue #79 ke liye additive, sealed, read-only `insights_snapshot` route: Windows `2.7.10`, source `opencode/windows-readonly-insights` @ **`7eb1b29`**.
- 3 files: `windows/insights_snapshot.py` (new), `windows/sync.py` (route wiring), `windows/tests/test_insights_snapshot.py` (focused contract tests).
- Single authoritative accounting engine Windows hi hai. Koi posting/settle/pay/delete route phone ko naya nahi milta. Existing receipts, vouchers, original IDs, timestamps aur history unchanged.
- Source lock (git blob IDs): `insights_snapshot.py` = `68433421f7834cf09afe7ff4712a5b7253c3a0de`; `sync.py` = `01fd6d80e5e1ad16bb5dbe3ab2664afab270196a`; focused tests = `077249c82dffb5df5b5437070691a3355ea496a1`.
- Protocol: `PROTOCOL=1`, `MIN_PROTOCOL=1`, `MAX_INSIGHTS_BYTES=2_500_000`. Har snapshot `server_id`, `epoch` aur sealed provenance ke saath aata hai; unknown route par phone guessed figures nahi banata.

## 2. Android development status — READY (review-only)

- Chaar read-only financial screens: Mera Hisaab, Udhaar, Party Ledger, Project Summary. Source `opencode/android-readonly-insights` @ **`114e1a6`** (aakhri commit docs-only hai; code `d44e2d4` aur device-tested `9f53320` se byte-identical — merge ne koi `android/` file nahi badli).
- Naya module `android/src/core/insights.js` (blob `addb371b4a6c2e8e6aa317559613eb92fb5de570`); UI `android/src/main.js` (blob `6ab66116ea2dd9d9eb8166921c07f57eac7a5590`) aur `android/www/app.css`.
- Period-filter bug fix (`9f53320`): jab period snapshot cache me na ho to Apply par phone Windows se on-demand fetch karta hai; har render par force refresh nahi. Regression `android/test/screens.mjs` me hai.
- Version `1.0.9 / versionCode 109` unchanged. Production package `com.kharchabook.lite` untouched; isolated test package `com.kharchabook.lite.pairingtest` hi install hua tha.

## 3. Exact integration dependency aur order

```
main (56cd667)
 ├── PR #82  opencode/android-1.0.9-audit        -> main          (review-only dependency; tip 2208c06)
 ├── PR #80  opencode/windows-readonly-insights  -> main          (independent, kabhi bhi)
 └── PR #81  opencode/android-readonly-insights  -> audit branch  (tip d44e2d4)
             └─ retarget to main AFTER #82
PR #74  feature/unpaid-bill-receipt -> main  =  HOLD, is order ka hissa nahi
```

- `main` ko audit me merge karke **`2208c06`** banaya (conflicts sirf `CHANGELOG.md`, `HANDOFF.txt`, `PROGRESS.md` me the; dono taraf ka content preserve kiya gaya).
- Updated audit ko insights me merge karke **`d44e2d4`** banaya (conflict sirf `PROGRESS.md` me tha, dono taraf preserve).
- `git merge-tree` simulations: audit→main, insights→audit, insights→main, windows→main — **0 conflicts**.
- Local combined integration tree **`db7f9cc`** (detached, push nahi kiya gaya) me teeno branches successfully merge ho gayi; koi conflict nahi.
- PR #74 kisi bhi insights/audit branch ka ancestor **nahi** hai; kisi diff me uska code/file nahi.
- Secret-like material scan: PR #80/#81 me **0 matches**; audit me sirf 2 documentation lines hain ("keystore outside source tree") — koi key, keystore ya password nahi.

## 4. PR status (sab OPEN / UNMERGED / MERGEABLE)

| PR | Base ← Head | Commits / Files | State |
|---|---|---|---|
| [#80](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/80) | `main` ← `windows-readonly-insights` | 1 / 3 | OPEN, UNMERGED, MERGEABLE |
| [#81](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/81) | `android-1.0.9-audit` ← `android-readonly-insights` | 7 / 36 | OPEN, UNMERGED, MERGEABLE |
| [#82](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/82) | `main` ← `android-1.0.9-audit` | 45 / 41 | OPEN, UNMERGED, MERGEABLE (review-only dependency) |
| [#74](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/74) | `main` ← `feature/unpaid-bill-receipt` | 4 / 9 | OPEN, UNRELEASED, HOLD |

Issue #79: [approval](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/issues/79#issuecomment-7083887195) · [compile evidence](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/issues/79#issuecomment-7083669034) · [backward compat](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/issues/79#issuecomment-7083843993) · [PR links](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/issues/79#issuecomment-7083892332) · [physical device PASS report](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/issues/79#issuecomment-7084198485).

## 5. Full PASS / FAIL / SKIPPED evidence

Sab tests disposable data par chalaye gaye — real books aur production pairing never touched.

| Suite | Result | Command / evidence |
|---|---|---|
| Windows focused snapshot contract | **4/4 PASS** | `python -m unittest tests.test_insights_snapshot -v` |
| Windows full Python suite (combined `db7f9cc`, 23 Nov 2026) | **233 OK / 4 SKIPPED** | `python -m unittest discover -s tests -v` |
| Android integration (combined `db7f9cc`, 23 Nov 2026) | **ALL 26 PASSED** | `node --no-warnings test/run.mjs python <windows-source>` |
| Android headless UI regression (post-fix) | **20/20 PASS** | `node --no-warnings test/screens.mjs python <windows-source> <playwright>` |
| Android physical Vivo screens | **26/26 PASS** | isolated `com.kharchabook.lite.pairingtest`, serial `10FF3H02QE0004Y` |
| Offline / stale / recovery (device) | **4/4 + 3/3 PASS** | reverse tunnel remove/restore |
| Merge conflict simulations | **0 conflicts** | `git merge-tree --write-tree --name-only` × 4 |
| Whitespace / patch sanity | **PASS** | `git diff --check` teeno PR diffs par, exit 0 |

**Test-harness notes (product defects nahi):** combined integration tree me `node_modules` na hone ki wajah se ek `screens.mjs` attempt `ERR_MODULE_NOT_FOUND` par ruka; doosri attempt me galat (purana, insights-route-ke-baghair) Windows source diya gaya to issue #79 check timeout hua. Dono invocation errors the. Correct Windows insights source (`kb-windows-readonly/windows`, hashes ooper locked) ke saath dobara chalane par **ALL 20 PASSED**. Koi product code change nahi kiya gaya — sirf command/source correct kiya gaya, aur dono attempts ka record yahan hai.

**SKIPPED (honest):** 4 legacy V1 Python tests — original V1 source unavailable. Real-books accountant review pending; tax (`T-No`) aur multi-currency (`M-No`) owner-deferred; camera/QR scanner is run me exercise nahi hue. Inhe kabhi PASS nahi kaha gaya.

**Coverage note:** Android code `9f53320` → `d44e2d4` byte-identical hai, isliye device/UI/integration evidence release-tip par bhi valid hai. Windows focused + full suite combined tree par dobara chalaya gaya.

## 6. Physical device results (preserved evidence)

- Device: vivo `V2427`, Android 16 / SDK 36, serial `10FF3H02QE0004Y`.
- Test APK SHA-256: `1C89AA8FC1279EC8DCD9672EBD6569559F1EA7B723C72726169B314CE91E9B6A`; production 1.0.9 hash before/after `F287564AFAEB0FC7679A5E76EC0BBC0CAB4FA5AC35E66519D80D55B533562067` (unchanged).
- Disposable server `kb-device-insights-9cam7mc8`, port `50780`, `server_id 1f9259d0c4127e2b`, app 2.7.10; synthetic Rs 55,000 expenses + Rs 20,000 bills. Tunnel aur server cleanup ho chuke hain; sirf isolated test package device par reh gaya hai.
- Chaaron screens PASS: Hisaab Rs 55,000 / difference Rs 0 / 5 review rows; Udhaar Rs 20,000 / `BILL-79-0`, `BILL-79-1`; Party Ledger 2 suppliers + voucher date `11/11/2026`; Projects Rs 30,000 + Rs 25,000 unclassified.
- 8 light/dark PNG screenshots: `docs/evidence/issue-79/device/` (CDP media emulation; phone theme nahi badla). Detail: `docs/ANDROID_READONLY_INSIGHTS_EVIDENCE.md`.
- **Test APK ka PASS production APK acceptance ke barabar nahi** — production-device sync abhi owner HOLD par hai.

## 7. Build / release readiness checklist (no release)

**Already validated (signing/live data ke baghair):**
- [x] Windows 2.7.10 source locked @ `7eb1b29`; full suite 233 OK / 4 skipped.
- [x] Android 1.0.9/109 source locked @ `d44e2d4`; integration 26/26, UI 20/20, device 26/26.
- [x] JDK 21 (Temurin 21.0.13.1) / SDK 36 compile verification on integrated tip `d44e2d4`: `npm run sync` + `android/gradlew.bat -p android clean assembleDebug --offline` — BUILD SUCCESSFUL; unsigned debug APK SHA-256 `4A77B98546CB090D47C7A415030B56207EBC86A895F55B6494F5E14BAF227F26`. Clean rebuild produced the identical hash (reproducible). Requires `JAVA_HOME=<jdk21>` and `ANDROID_HOME=C:\Users\abc\AppData\Local\Android\Sdk` in the shell. Compile-only — never installed, signed or released.
- [x] Version sequence: Windows 2.7.10 → owner decides next bump; Android 109/1.0.9 → owner decides next bump with `-PkbVersionCode/-PkbVersionName`. No version changed in PRs.
- [x] Compatibility matrix: Windows 2.7.10 + Android 1.0.9 = full insights; older Windows without route = phone keeps last verified figures + stale warning, no guessed numbers; protocol 1 / min 1; sealed snapshots ≤ 2.5 MB.
- [x] Cross-platform protocol, security, backward compatibility, no-duplicate-transaction, no-unauthorized-access, no-mutation-from-read-only, original-ID preservation — covered by focused/integration/device suites above.
- [x] Release order documented: **Windows first, Android second** (phone route Windows par depend hai; old-PC fallback already tested).

**Release runbook gates jo abhi chalaye ja sakte hain:** `python -m unittest discover -s windows/tests -v`, `node --no-warnings android/test/run.mjs python <windows-source>`, `node --no-warnings android/test/screens.mjs python <windows-source> <playwright>`, `git diff --check`, `gradlew assembleDebug` (unsigned), `git merge-tree` conflict check.

**Owner-only gates (abhi nahi kiye aur nahi karne chahiye bina approval):** signing keystore props `KB_ANDROID_KEYSTORE_PROPS`, production data install/sync, publish, release, merge, real-books accountant review.

**Rollback (abhi kuch merge/release nahi hua):** sabse simple rollback = PRs OPEN chhodna ya head branches ko previous tip par reset karna (`2208c06` → `e288829`, `d44e2d4` → `9f53320`, Windows `7eb1b29` → parent). Future merge ke baad `git revert <merge-commit>`; Windows se pehle `KHARCHABOOK_HOME` ka backup; Android par pichhla signed 1.0.9/109 wapas install karna owner ke through. Read-only insight route additive hai — aggre gate fail par phone purane sync par chala jata hai.

## 8. Pending owner approvals (sirf ye baghair nahi ho sakte)

1. PR #82 (audit dependency) review/approval.
2. PR #81 ko `main` par retarget karna (#82 ke baad) aur review/merge.
3. PR #80 review/merge (Windows first).
4. PR #74 ka HOLD decision.
5. Real books ka professional accountant review (fake PASS nahi).
6. Production Vivo pairing/sync testing ka HOLD uthana.
7. Signing environment (`KB_ANDROID_KEYSTORE_PROPS`), publish aur release authorization.
8. Tax (`T-No`) aur multi-currency (`M-No`) scope decision.

## 9. Exact remaining steps to publish safely (owner-authorized, abhi EXECUTE NAHI)

1. Owner PR #82 approve kare → PR #81 base `main` par retarget kare → diff dobara feature-only confirm kare.
2. PR #80 (Windows) merge kare; 2.7.10 ya owner-chosen version se packaged build banaye; full suite + release-runbook gates dobara chalaye.
3. Windows build owner ke real environment me install/verify kare (backup pehle).
4. PR #81 (Android) merge kare; `gradlew assembleRelease -PkbVersionCode=<owner> -PkbVersionName=<owner>` owner keystore props ke saath; SHA record kare.
5. Isolated/safe device par naya signed build verify kare; production pairing/sync HOLD tabhi uthaye jab owner explicitly kahe.
6. Publish/release owner ke channel par kare; issue #79 final comment me version/hash/PR links update kare.
7. Koi failure par section 7 ka rollback follow kare.

---

**Safety holds ab bhi zinda hain:** production Android app/pairing untouched · real Windows books untouched · signing keys untouched · PR #74 HOLD · koi merge nahi · tax/multi-currency deferred · 4 legacy tests SKIPPED · test APK PASS ≠ production acceptance · koi emulator nahi · nayi physical-device operation bina zaroorat repeat nahi ki gayi.

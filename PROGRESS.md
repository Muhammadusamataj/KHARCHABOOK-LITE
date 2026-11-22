## Issue #79 — read-only Mera Hisaab, Udhaar, Party Ledger, Project Summary — 2026-11-22 (development-complete, UNRELEASED)

Four Windows-derived read-only screens implemented on branch `opencode/android-readonly-insights`:
Home tiles, provenance/`Last synced`, stale/offline cached figures, period filters, supplier search
and voucher/type filters. One additive sealed `insights_snapshot` route on the existing paired
`/api/sync` channel (Windows branch `opencode/windows-readonly-insights` commit `7eb1b29`, pushed).
No phone-side accounting, posting, settle/edit/delete, schema change, signing, release or live-data
change; PR #74 untouched. Disposable-data gates: Windows focused **4/4**, full Python **233 OK / 4 skipped**,
Android integration **26/26** (adds old-Windows `unknown_route` backward-compat regression), headless-Edge UI **20/20**, `node --check`/`npm run bundle` OK.
Unsigned `assembleDebug` compile check **BUILD SUCCESSFUL** (JDK 21/SDK 36, APK SHA-256
`AF498AF7A7B7B117B88CE34AC83E3476CFE6D4CF4DCEFF0F1B51726A1CF46103`) — never installed/signed/released.
18 working light/dark screenshots in `docs/evidence/issue-79/`. Details/limits:
`docs/ANDROID_READONLY_INSIGHTS_EVIDENCE.md`. Physical-device run for these new screens, production
pairing/sync and accountant review of real books remain pending; released APK unchanged.

## Android 1.0.9 source audit — 2026-11-22 (tested, unreleased)

OpenCode now owns Android development. Isolated branch `opencode/android-1.0.9-audit` from `15a190d`: audited the real Capacitor/JDK21/SDK36 source, aligned metadata to shipped 1.0.9/109, added protocol/row-field drift guard, a 200-entry push regression, and fixed unbounded voucher assignment (`too_many` at 201 ops) with `PUSH_BATCH=40`. Disposable PC logic suite against `J:/kb-unpaid-receipt/windows`: **ALL 24 PASSED** (baseline 21), including `201-voucher assignment + refresh 376 ms`. Extra disposable suites: signed-update verifier **7/7**, relay adapters **3/3**, headless-Edge screen suite **19/19** plus photo-first **3/3** (browser substitutes, not native/device evidence). `npm ci`, `npm run sync`, `node --check`, and unsigned `assembleDebug` **BUILD SUCCESSFUL** (`com.kharchabook.lite` 109/1.0.9, SDK 36, APK SHA-256 `004170d5...dc2726ea`). Physical Vivo V2427 checked read-only on ADB 5038: installed 1.0.9/109 hash `f287564a...562067` matches published release; no pairing/sync/data change. No emulator, signing key, publish or release. Details and blockers: `docs/ANDROID_1_0_9_AUDIT.md`, matrix: `docs/ANDROID_FEATURE_MATRIX.md`.

## Stable shared feed — Android 1.0.9 and Windows 2.6.13

The owner reported the Vivo post-update checks were okay after manually installing the exact 1.0.9 build 109 APK. The already issued Android sequence 10 was promoted to the [shared GitHub Latest release](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/android-v1.0.9) alongside the exact Windows 2.6.13 sequence-25 assets. Older versioned releases and manual downloads remain available.

Anonymous checks through the existing repository address used both applications' update verifiers. Android 1.0.8 selected 1.0.9 and downloaded the matching signed APK. Android 1.0.9 reported up to date. Windows 2.6.12 selected 2.6.13 and downloaded the matching Setup. Windows 2.6.13 reported up to date. Neither payload nor signed manifest changed during promotion. Evidence is on J: under Android-Live-109-Verif/public-testing.

## Android 1.0.9 manual testing release — 2026-11-16

Published [Android 1.0.9 testing](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/android-v1.0.9), build 109 and signed sequence 10. The APK, compact signed ZIP, manifest and detached signature were downloaded anonymously and matched their exact SHA-256 hashes. The compact ZIP carries the exact issued manifest, signature and build 109 APK. The full historical ZIP stays in local staging. Windows 2.6.13 remains Latest with the unchanged public Android 1.0.8 OTA feed.

The owner's Vivo had the exact published build-108 APK and the matching release signing certificate. The owner reported pairing and zero pending entries. The exact compact ZIP was copied to Downloads and its hash verified on the device. The owner installed the update manually. The installed production APK was independently verified as build 109 with the same SHA-256 as the release. The owner is checking accounting data, receipts and pairing after the update. Those preservation checks are pending. Existing native isolated-app results stand.

## Vivo native edit and file picker — 2026-11-16

The isolated Vivo test package, build 109, ran against packaged Windows 2.6.13 and a disposable J: register. Android hardware Back closed Entry Preview. Windows-origin Edit was absent with permission disabled. Enabling the paired test device's register-edit permission exposed Edit. Saving an authorized amount change from Rs 5,000 to Rs 5,123 posted once, kept the ledger at two entries and changed the total from Rs 15,125 to Rs 15,248. The edit preserved the registered entry ID, original voucher V1, creation timestamp, expense date, receipt association and SHA-256. Windows recorded a phone-origin audit event. Register-edit permission was disabled again after the check.

Android DocumentsUI selected a 181-byte synthetic PNG. The Windows download matched SHA-256 `52ad83ecb9fff7c9585ac05b65da90cdc78318510e5328500afa47946e2da63b`. The existing receipt remained attached, and the picker did not alter entries or totals. Follow-up receipt and independent document preview did not complete before wireless debugging disconnected.

The owner confirmed the Vivo is the only available phone. These results use the isolated test application ID. The exact production-identity 1.0.8 to 1.0.9 signed upgrade remains unverified. Android 1.0.9 build 109 sequence 10 stays staged. The public Android feed continues to serve 1.0.8.

## Android signed 1.0.9 — physical upgrade pending

The exact signed release is staged privately at `J:/KharchaBook_Archive/Disposable_Test_Work/Android-Quiet-Precision-Integration/next-unsigned-9d570d0/signed-seq10`. Android 1.0.9 build 109 and signed-update sequence 10 are already issued. APK SHA-256 `f287564afaeb0fc7679a5e76ec0bbc0cab4fa5ac35e66519d80d55b533562067`. The 1.0.8 and 1.0.9 package certificates match. Signed manifest, ZIP, exact APK bytes and tampering rejection passed with the existing app verifier.

The separate Vivo test package already passed QR, Photo first, keyboard, offline process restart, debug in-place upgrade, pairing preservation, exact receipt bytes and repeated Wi-Fi sync. The real release-identity 1.0.8 → 1.0.9 in-place check is still pending on the separate test phone. Its synthetic Windows fixture, sample receipt and local signed test ZIP are ready on J:. Keep the current Android feed at the verified public 1.0.8 build 108 sequence 9 until Android acceptance. Windows 2.6.13 sequence 25 is independently public and verified.

# KharchaBook development progress

## Vivo native Photo first and Windows sync — 2026-11-16

**Physical Vivo V2427, disposable package:** The owner scanned a native QR and opened Vivo Review Plot. With the Windows test server stopped, Photo first opened the camera, the keyboard worked, and the owner saved a Rs 125 expense with the original photo. The Android SQLite snapshot confirmed one pending expense and one pending receipt while the confirmed register remained at Rs 15,000 and one entry.

**In-place debug build 108 → 109:** Both APKs use the isolated test application ID and the same debug signing certificate. SQLite and original receipt checks matched before restart, after force-stop/reopen, and after installing build 109 over build 108 while the Windows test server stayed offline. The entry and operation IDs, V2, creation timestamp, pairing fingerprint and 3,960,554-byte receipt were preserved.

**Direct Wi-Fi sync:** Restarting the packaged disposable Windows server and reopening the test app synced without re-pairing. Android marked the entry and receipt synced. Windows had two transactions, Rs 5,125 in expenses and Rs 15,125 including the opening balance. The original Windows V1 entry and its timestamp were unchanged. V2 retained its ID and creation timestamp. The one associated receipt downloaded through the Windows attachment endpoint matched the phone's original SHA-256: `66be0d55a591a008c722b47a4815a9e1b037415ca70bc30661be2702fc1a7f53`.

Native screenshots and snapshots are retained locally in the disposable fixture. After reconnecting wireless debugging, a second launch on the same physical Vivo authenticated to the packaged Windows server. The repeat sync left the Windows register at two entries, Rs 5,125 in expenses and Rs 15,125 total. The synced expense retained V2 and its creation timestamp, with exactly one receipt whose downloaded SHA-256 still matched. Production-signed installation, native file picker, hardware Back, Windows-origin historical editing on-device and the 10–15 second entry target remain unverified.

The unsigned Android 1.0.9 build 109 candidate is staged under the Android integration test root at `next-unsigned-9d570d0`. The APK metadata reports the regular application ID, and all seven packaged web assets matched both the previously reviewed unsigned preview and the debug app run on Vivo. SHA-256 `3945ac94238434f99c75f11d9469d0dbfd2f3027c48928a79fc497a5039d1cc0`. The build version is provisional until the authorized issuance check. No signing sequence was issued.

A focused privacy inspection inventoried all 1,108 entries in the exact unsigned build-109 APK and checked assets and DEX for known private fixtures and signing material. The local 1.0.8 build-108 sequence-9 baseline manifest signature and exact APK SHA-256 verified against the app trust key. Final signed APK verification, authorized issuance records and an isolated same-package signed upgrade remain pending.

## Android Quiet Precision integration — 2026-11-15

The Android integration branch combines the draft Home, Register, Add/Edit, Detail and Settings layouts with amount sorting, exact amount/date/voucher search and Recently Added. A Home or Settings Add action asks which register to use when multiple registers exist. Description and amount are at the top of Add/Edit, with Save and Cancel always reachable in the browser at the checked phone dimensions. Register actions, supporting documents, receipt capture/picker, QR/PIN, Settings and signed-update controls still use the existing flows. Recently Added reads recorded timestamps without writing to the ledger.

The combined browser run passed 20 checks against a disposable Windows server. It covered pairing status and QR/PIN with browser substitutes, navigation and register selection/cancel, sort and exact search with unchanged ledger snapshots, rate calculation, multi-line vouchers, receipt attachment, offline entry/edit, and Save/Cancel. [Matching light/dark before-and-after evidence](docs/ux-evidence/android-quiet-precision-integration/README.md). Physical Android camera, keyboard, file picker, hardware Back, historical Windows-entry editing and in-place APK upgrade remain pending.

The private [integration PR #9](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/9) remains a draft. Android SDK 36 and JDK 21 produced an unsigned APK from the app source in commit `63830c8559b4cf807abf59c98e23741299fe76d3`. Package `com.kharchabook.lite`, build 108/version 1.0.8 were verified as preview metadata only. Packaged web assets match the reviewed files. APK SHA-256 `c747c2f192c5564ab5a6039550cfa7bca0f3f0b9e4659442b76e15f9929ee88a`. ADB listed no connected devices. The published Android APK and sequence 9 remain unchanged.

Photo first now uses the register visit that opened the camera. A capture returning after navigation cannot open an expense draft on a later visit. The focused browser run passed three checks, including QR pairing with the browser substitute and the full Photo first action. With the Windows route unavailable, the phone UI showed one pending expense and the Windows ledger stayed unchanged. On reconnect, the exact captured SHA-256 reached one Windows entry, with one receipt after repeat sync. The rebuilt unsigned APK includes the correction from `49ec4cd` and matches the reviewed bundle. Its SHA-256 is `29dcdc5937cc502c02ac76765db9dd31e9149f61eec461fc88cf09208ac3f712`. The earlier preview is archived by hash. Physical capture, SQLite persistence on the phone and signed APK installation remain unverified for the combined source.

Wi-Fi rediscovery reproduced a timeout on the reachable computer in the disposable Android/Windows integration test. The phone now reserves and persists counters in one write before scanning for the computer, while the normal handshake still uses the existing request path. The focused address-change and restart run passed 2/2. The rate-basis, older-PC and permission/conflict run passed 3/3. The intermediate broad run passed through offline restart, interrupted retries, receipt-byte integrity, restore review, revocation and large-register sync before a handshake interception assertion exposed the need to retain the normal request path. All these runs used Node SQLite and a simulated network.

On Vivo V2427, ADB installed `com.kharchabook.lite.pairingtest` and verified the installed APK hash `729064e3b12fbde07d38388f781450ec15f9f3e4fd1fa4ba3ad75add75883e02`. This debug build includes the Photo first fix. The phone went to sleep before native pairing completed. The idle test listener was stopped, preserving the disposable `Vivo Review Plot` fixture on J:. On-device QR, camera, keyboard, restart and signed in-place update are still open.

Gradle rebuilt the unsigned APK from the reviewed rediscovery source at `148a53a`. The bundled CSS, HTML and JavaScript match the staged output. SHA-256 `d52a0c372174d331605d848452f504691a7f50eb1c8df84ffe2383d7edf69614`. The prior unsigned preview is archived separately. The signed public Android release remains 1.0.8 build 108.

## Windows native backup folder picker acceptance

Gate C passed in the packaged Windows 2.6.8 app using its actual native dialog and a disposable database. Folder A saved and persisted, Cancel left Folder A unchanged, and Folder B saved and persisted. The parity matrix now records 127 direct passes, 2 equivalent controls, 0 failures and 480 not individually verified. All four Windows release-critical gates pass. Windows-only GO for release-candidate preparation. [Picker evidence and screenshot hashes](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#actual-windows-folder-picker-acceptance).

Actual 125% Windows display scaling passed for Dashboard, Register, Add/Edit Expense, Backup Settings and the native folder picker. Save and Cancel were visible and unobstructed, and the synthetic ledger stayed identical. Actual 150% and native Android verification remain open. [125% evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#actual-windows-125-display-scaling).

The packaged Project Tools delete confirmation and Recently Deleted register restore passed on synthetic data. Close and Cancel made no delete request. Confirm and Restore preserved both entries, the balance, original IDs, vouchers, timestamps and both attachment hashes. Latest parity counts are 130 PASS, 2 equivalent, 0 FAIL and 477 not individually verified. [Register recovery evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#project-tools-register-deletion-and-recovery).

## Android register search

Standalone search amounts match the amount field exactly. Formatted amounts such as `Rs. 25,000.00` work inside searches with comma or pipe alternatives. Search accepts expense dates in ISO and day/month/year formats and exact voucher queries such as `voucher:V90`.

The Android bundle and the initial **17/17 disposable browser checks** passed on top of the amount sorting draft. The search test covered numeric false positives in descriptions, nearby amounts, formatted alternatives, exact vouchers, dates, sorting, creation-date filtering and an unchanged Windows ledger snapshot. Native Android and actual Windows 150% scaling remain unverified.

Search navigation follow-up: the new regression test reproduced a null focus error after leaving a register with a search refresh pending. Delayed refreshes are now scoped to their register, and focus restoration checks the current screen. The search draft passed **18/18** browser checks. The combined Quiet Precision, amount sorting, Recently Added and search candidate passed **20/20** with synthetic data. Native Android interaction is still tracked separately.

The Android UI also passed **19/19 browser checks** in a disposable integration of the Quiet Precision (`933c8ef`), Amount Sorting (`4357dcc`), Recently Added (`96509ca`) and Search (`8754306`) draft code. The run included Home navigation, offline edit, unknown creation timestamps, exact search with sorting and date filters, and an unchanged ledger snapshot after searching. Browser substitutes handled native Android plugins. The draft PRs remain separate.


## Quiet Precision Android register refinement — 2026-11-15

Grouped the always-visible **Sort by** and **Entry creation date** controls into a compact register toolbar. Labels and selectors align in two clear rows, reducing vertical clutter while keeping every choice immediately visible. Search, sorting and date-filter handlers are unchanged. Rebuilt the local Android web bundle from source; no APK was built.

Verification: `npm ci` from the locked Android dependencies, `npm run bundle`, JavaScript syntax checks, and the focused browser screen suite **16/16 passed**. At 360, 392 and 412 px widths, both controls stayed visible with no horizontal overflow. On synthetic entries, Recently Added First + Last 7 Days showed all three rows; clearing the filter restored the same rows and Rs 352,500 filtered ledger total. Browser plugin substitutes were used; native Android display and interactions remain unverified.

Synthetic before/after screen captures: [before](docs/ux-evidence/quiet-precision/android-register-before.png) · [after](docs/ux-evidence/quiet-precision/android-register-after.png). No accounting, database, sync, voucher, receipt, or update logic changed. Windows Gate C and actual Windows DPI remain deferred and unverified. PR #2 remains draft.

## Windows-origin expense editing — Windows 2.6.7 / Android 1.0.8 (108)

Implemented and tested against disposable data. In Windows Settings → Phone Access, choose **Allow register edits** for the specific paired phone and sync the phone once. Android can then queue edits for confirmed register entries offline. Windows still checks permissions, the backup epoch and the ledger revision before posting. The confirmed total stays in place while an edit is pending. Older servers leave the edit queued. Windows-origin edits use direct sync.

Focused checks cover permissions, old-server behavior, offline restart, Windows conflict, backup-epoch mismatch, retries, phone-origin edits, original vouchers and timestamps, receipt hashes and KB-22 amounts.



## Published baseline
Windows 2.6.6 sequence 17 stable and Android 1.0.7 sequence 8 testing prerelease are on the public binary release repository. Physical Android upgrade verification remains outstanding. See the previous KB22 development note for earlier test commands and the KB01–KB21 audit for historical evidence.


## Released Windows 2.6.7 and Android 1.0.8
Windows stable sequence 18 and Android testing prerelease build 108 sequence 9 are published in KHARCHABOOK-LITE-UPDATES. The populated Windows 2.6.4 signed Settings upgrade passed. Packaged Windows single-device authorization and disposable Android client offline, conflict, and direct-sync tests passed. Android release certificate continuity and signed ZIP verification passed. No disposable Android device was attached, so signed APK in-place preservation and on-device Edit UI remain pending.
Anonymous Windows signed feed discovery and installer digest verified. Android APK and ZIP public downloads verified. Windows full offline ZIP remains local because its historical setup binaries contain private examples. No live installs.

Windows startup fix (development): Start with Windows now recognizes Setup-registered custom install paths. Four focused checks passed. Packaged upgrade and Windows sign-in verification pending.

Windows 2.6.8 (signed sequence 19): custom install startup verified in Windows Sandbox. Signed 2.6.7 upgrade preserved the disposable database and attachment hashes. Enabled Start with Windows from General and verified tray launch with --tray. Android remains 1.0.8.

Hosted Android checks: the existing Android 1.0.8 saved repository URL uses /releases/latest/download. Keep the exact Android signed manifest, signature and advertised APK on every new latest Windows release of the shared public updates repository. Verified the public downloads and Android trusted signature, code selection and APK SHA-256. Device install was not performed.

## Quiet Precision development acceptance
The UX branch includes current development history. The attached prototype and PR design specification guided platform CSS changes. Figma was rate-limited. The source inventory captured 1,208 template and handler references before changes. The count is not a functional pass count.
Unsigned packaged Windows Edge checks passed 18 targeted assertions at 1280×720, 1366×768 and 1440×900 across light and dark themes. Overview, exact amount search, register, entry preview, edit form, reachable Save, Cancel and General settings were exercised. Original ledger rows and totals matched. Packaged project suite passed supplier, filters, overall budget, contractor, receipt review, document list and milestone workflows.
Android shares the revised surfaces and Inter font, with source-level browser checks using simulated Android plugins. Full control-by-control acceptance, Windows scaling, native Android keyboard and device workflows remain open. Never ship this as fully verified. No production install or signing.
[Parity matrix](UI_FEATURE_PARITY_MATRIX.md) · [before and after evidence](windows/docs/quiet-precision-evidence)

Acceptance evidence: packaged Windows project and schedule suites both passed, including supplier, contractor advances, budget, receipt review, document listing, milestone, photo and correction history flows. The Android browser suite passed 15/15 at 360×760 with simulated native plugins. Stale status assertions were aligned with current text and the denied-edit case now targets a Windows-origin entry.

## Quiet Precision remaining parity acceptance
Baseline: Windows source 2.6.8 (issued stable sequence 19), Android 1.0.8. No application code changes in this acceptance checkpoint.
The static matrix consolidates repeated markup into template controls and retains the old source occurrences for traceability. Runtime-generated choices and all permission/validation branches are still incomplete. See the matrix for explicit evidence rather than inferring a pass from unchanged markup.
Packaged Windows: all eight Settings tabs navigated; Back Up Now and Verify passed; Merge and confirmation-gated Replace preserved disposable register/entry IDs, vouchers, timestamps, total and receipt/supporting-document SHA-256. The separate filtered export test exercised Excel and PDF save, then opened both files independently and verified the in-period Rs 144,900 entry and exclusion of out-of-period entries.
Packaged Windows Edge layout checks at 125% and 150% emulation passed on a 19-entry fixture with long text, large amounts, focus and reduced motion. The narrow register uses its existing compact entry action. Actual Windows display scaling remains unverified.
Source-backed Edge checks passed Bill Book PDF, Project File file upload/reuse/linking/removal and handover, authenticated LAN upload/view, import and bulk delete with History undo, and numeric validation. Prior packaged project and schedule passes reused. No application regression demonstrated. A zoom test locator initially targeted the hidden desktop table below the existing responsive breakpoint; corrected the check to target the visible entry action.
Android browser evidence remains 15/15 from prior acceptance. No disposable Android phone was available. Native keyboard, picker, camera, QR, installation, back navigation and on-device edit confirmation remain unverified. Advanced Settings actions, manual transfer UI, all export variants, shortcut coverage and all remaining matrix items are pending. PR stays draft.

- Quiet Precision draft: 14 additional risk-based workflows passed. [Evidence and remaining gates](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md).

## Release-critical follow-up
Five additional redesigned packaged Windows workflows passed: (1) manual encrypted transfer, password validation, cancelled unlock, correct unlock, Merge and Undo; (2) report logo upload, reload persistence and removal; (3) category rename cancellation/save and reorder; (4) receipt viewer invalid replacement rejection, successful replacement, cancelled removal and confirmed removal; (5) slash, Q, V, N and Escape with an unsaved draft restored on reopen and no posted transaction. Scripts: e2e_quiet_precision_critical.cjs and e2e_quiet_precision_critical_follow.cjs. IDs, vouchers, amounts, creation timestamps and totals were unchanged where checked. Prior attachment hash and API recovery results remain the evidence for byte integrity and recovery; viewer removal recovery was not exercised through the UI.
Windows NO-GO remains: redesigned device grant/revoke and denied UI after revocation, signed feed save/check/download/ready cancellation, backup destination and password settings, and receipt recovery through Recently Deleted still need direct UI evidence. Native Windows scaling and native Android checks remain separate unverified gates. No application code, live data or published releases changed.


## Quiet Precision final Windows gates — 2026-11-15

Packaged PR #2 disposable acceptance: Phone Access grant/revoke and denied edit **PASS** using an encrypted simulated paired client; signed update feed save/check/download/ready/cancel, invalid feed, and current-version response **PASS**; receipt removal and Recently Deleted restoration with attachment SHA-256 and ledger identity checks **PASS**. Backup destination persistence/validation and encrypted backup/password/restore checks passed inside the app, but actual native Windows folder picker selection/cancel remains **UNVERIFIED**, so Gate C is not closed. Windows-only recommendation remains **NO-GO pending that native dialog check**.

Matrix updated: 609 unique static controls, 126 PASS, 2 covered by equivalent, 0 confirmed FAIL, 481 NOT TESTED. Do not interpret the 17 added control rows or these four workflow results as full parity. Android native/device checks and actual Windows DPI checks remain unverified. Evidence and limitations: [Quiet Precision risk acceptance](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md). No application behavior changed; PR remains draft.

## Native Windows acceptance follow-up — 2026-11-15

Gate C remains UNVERIFIED. Desktop access failed at initialization with OS error 3 before the native folder dialog could be exercised. Actual 125% and 150% scaling were also unverified. Windows-only NO-GO remains pending the picker check. See [risk acceptance evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md). Matrix counts are unchanged.

## Desktop access diagnosis — 2026-11-15

Targeted recovery confirmed the desktop runtime still fails before plain JavaScript execution after a kernel reset. The exact missing internal path remains unknown. Active Windows console session and installed Node were verified. The packaged disposable Windows 2.6.8 app independently started and passed its health check, then its isolated process was closed. Native picker and actual 125%/150% DPI remain UNVERIFIED. No application defect was demonstrated. Windows-only NO-GO and all matrix counts remain unchanged. Detailed environment and package evidence is in windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md.

## Android register amount sorting

Added **Amount (highest first)** to the Android register Sort by control. Existing Expense Date and Recently Added First options remain, and sorting composes with the existing text/exact-amount search and Today/Yesterday/Last 7 Days entry-creation filters. Equal amounts keep newer known entry-creation times first. This changes presentation order only.

Focused UI test added to `android/test/screens.mjs` using the existing synthetic Plot fixture. JavaScript syntax checks passed. After `npm ci` using the existing lockfile, the focused browser screen test passed 15/15. It verified descending amount sort, combined exact/text search, the Last 7 Days filter, and identical ledger IDs, vouchers, creation timestamps, amounts and signed totals before/after sorting. Native Android interaction remains unverified. The updated UX base was then merged into PR #3 without rewriting history; the combined screen suite passed 16/16, including descending Amount sorting, composed search/date filters, responsive controls, and unchanged ledger identities/totals.

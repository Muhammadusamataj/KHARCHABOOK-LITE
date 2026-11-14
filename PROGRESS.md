# KharchaBook development progress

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

# KharchaBook development progress

## Windows-origin expense editing — Windows 2.6.7 / Android 1.0.8 (108)

Implemented and tested against disposable data. In Windows Settings → Phone Access, choose **Allow register edits** for the specific paired phone and sync the phone once. Android can then queue edits for confirmed register entries offline. Windows still checks permissions, the backup epoch and the ledger revision before posting. The confirmed total stays in place while an edit is pending. Older servers leave the edit queued. Windows-origin edits use direct sync.

Focused checks cover permissions, old-server behavior, offline restart, Windows conflict, backup-epoch mismatch, retries, phone-origin edits, original vouchers and timestamps, receipt hashes and KB-22 amounts.

Release status: development candidate. Windows 2.6.6 sequence 17 and Android 1.0.7 sequence 8 remain the published versions. Signed disposable upgrades and physical Android verification are still required before publication.

## Published baseline
Windows 2.6.6 sequence 17 stable and Android 1.0.7 sequence 8 testing prerelease are on the public binary release repository. Physical Android upgrade verification remains outstanding. See the previous KB22 development note for earlier test commands and the KB01–KB21 audit for historical evidence.
Unsigned Windows Setup and Android release APK (package com.kharchabook.lite, build 108) compiled successfully in disposable staging. Windows packaged startup passed. Signed in-place verification remains pending.

# Android Quiet Precision browser evidence

The before captures render the app from the Windows 2.6.9 release documentation branch at `77676d0`. The after captures render the combined Android branch. Both sets use the real frontend, a 392 × 850 Edge viewport, matching synthetic Plot and General register data, and the same disposable Windows server code. Android platform plugins have browser substitutes.

| Screen | Light before / after | Dark before / after |
| --- | --- | --- |
| Home | [Before](before/light-home.png) / [After](after/light-home.png) | [Before](before/dark-home.png) / [After](after/dark-home.png) |
| Register | [Before](before/light-register.png) / [After](after/light-register.png) | [Before](before/dark-register.png) / [After](after/dark-register.png) |
| Add Expense | [Before](before/light-entry.png) / [After](after/light-entry.png) | [Before](before/dark-entry.png) / [After](after/dark-entry.png) |
| Entry Detail | [Before](before/light-detail.png) / [After](after/light-detail.png) | [Before](before/dark-detail.png) / [After](after/dark-detail.png) |
| Settings | [Before](before/light-settings.png) / [After](after/light-settings.png) | [Before](before/dark-settings.png) / [After](after/dark-settings.png) |

Run the focused `android/test/screens.mjs` harness as documented in `android/README.md`. Set `KB_ANDROID_CAPTURE_DIR` to a disposable path to capture both themes during the run. Set `KB_ANDROID_CAPTURE_ONLY=1` when collecting the comparable baseline from its source root. The baseline startup, pairing and capture checks passed. All 20 checks passed on the integration branch.

Actual Android device interactions, including keyboard, QR camera, file picker, Back and signed in-place upgrade, remain unverified.

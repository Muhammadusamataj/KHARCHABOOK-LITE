# Receipt status and viewer | Provisional interaction

The preview distinguishes six receipt states for the same synthetic voucher and owner. It keeps the status, file source and original voucher visible together.

| State | View action | Copy disposition |
| --- | --- | --- |
| Missing | No action | No linked file |
| Waiting to sync | View the phone copy | Discard is available after explicit confirmation |
| Checking original | Wait for verification | No original verification claim |
| Original verified | View the Windows original | No phone-discard action |
| Check failed | View unavailable | Failure text stays visible |
| Offline | View unavailable | Ask for Windows connectivity |

**24/24 state checks and 4/4 interaction sequences passed** in Chromium at 360 and 1280 × 800 in both themes. The tests checked voucher/owner, source text, available actions, no premature “Original verified” label in other states, dialog focus and Escape, and discard affecting only the simulated phone copy. The fixture produced zero mutation or external requests.

Source review: the application's pinned Android receipt preview checks byte length and SHA-256 in `android/src/main.js:439–440`. The review preview uses a synthetic document illustration and static selected states. Real capture, cryptographic verification, original-byte custody, and mobile gestures remain their own acceptance checks.

[Interactive HTML](receipt-status-preview.html) · [Per-case results](results.json) · [Harness](check.cjs)

![Phone copy, Windows original and integrity failure in both themes](receipt-status-preview.jpg)

This is P03-M11 preparation. Approval of labels/actions, native Android verification and production gates remain open.

# UX-06 | Android receipt viewer retains the previous image after a failed selection

**Medium severity, reproduced in Chromium with the Android browser adapter. Physical Android reproduction is pending.** A user reviewing several receipts can see the previous verified image immediately beneath the next receipt's failure message. That pairing makes the file on screen ambiguous. The mismatched file itself was rejected and its bytes never displayed.

## Reproduction

1. Open Synthetic Plot, then the confirmed Synthetic hardware entry for paper voucher SYN-701.
2. Select **View Windows receipts** and open `synthetic-valid.png`. The original synthetic PNG loads and the viewer reports **Verified receipt**.
3. In the same sheet select `synthetic-hash.png`. The file response has the expected length and a different SHA-256.
4. Expect the new selection to show the integrity error with zero preview images. Observe the error and one image with alt text `synthetic-valid.png`, from the previous selection.

The entry detail selector is `#dPcFiles`. The sheet reports status through `#pcFileStatus` and renders the image in `#pcPreview img`. At source commit `93eaff01960aaf100a8b33d3d899e3c8eacf5a22`, the integrity check precedes old URL revocation and content replacement, and the download catch handler updates status text. [Byte validation and preview](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/android/src/main.js#L439-L457) · [File-list and download handlers](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/android/src/main.js#L460-L499)

## Results

Six configurations used a 360, 392 or 412 px viewport, each at 850 px height in light and dark. **30 PASS, 6 FAIL**. All six failures were the same sequential selection case. Chromium 159.0.8154.6 ran the pinned renderer with `platform.web.js` and a disposable in-memory SQL database. The test hook substituted synthetic responses for `files_list` and read-only `file_chunk`. No network, paired computer, native filesystem or live financial data was used.

| Case | Expected and observed | Result |
| --- | --- | --- |
| Matching length and SHA-256 | Verified image, with exact fixture bytes | 6 PASS |
| Same-size SHA-256 mismatch from a fresh sheet | Integrity failure and zero images | 6 PASS |
| Incomplete chunk from a fresh sheet | Incomplete-file message and zero images | 6 PASS |
| Unavailable download from a fresh sheet | Fixture connection error and zero images | 6 PASS |
| Empty Windows file list | Empty state and zero images | 6 PASS |
| Verified file followed by a SHA-256 mismatch | Expected integrity failure and zero images. Observed integrity failure and the old image | 6 FAIL |

| 392 × 850 evidence | Light | Dark |
| --- | --- | --- |
| Verified receipt | [Screenshot](evidence/android-receipt-integrity/matching-image-392-light.jpg) | [Screenshot](evidence/android-receipt-integrity/matching-image-392-dark.jpg) |
| Previous image remains after the next selection fails | [Screenshot](evidence/android-receipt-integrity/previous-image-after-integrity-failure-392-light.jpg) | [Screenshot](evidence/android-receipt-integrity/previous-image-after-integrity-failure-392-dark.jpg) |

[Per-case expected and actual](evidence/android-receipt-integrity/results.json) · [Run log](evidence/android-receipt-integrity/results.log) · [Browser harness](evidence/android-receipt-integrity/check.cjs). The harness takes the pinned Android directory and output directory as arguments. Set `QP_PLAYWRIGHT` to the Playwright module and `QP_ANDROID_MODULES` to the Android `node_modules`. Exit 1 records the six reproduced acceptance failures.

## Design review

Clear the previous visual when the next file starts opening and identify the selected file next to its status. Show a preview only after that selection verifies. Preserve verified byte handling, original-file custody, direct-to-relay retry, URL cleanup and focus when closing the sheet. Retest sequential selections and a close during an in-flight download. Native chooser and gesture behavior remain gated by an authorized physical phone.

Related design acceptance is P03-M11-N04. Formal status remains TODO. P02-M02-N04 remains BLOCKED_ENV. This finding records evidence and changes no production code.

[Follow-up browser evidence](P02_UX06_ANDROID_RECEIPT_CLOSE.md) covers closing and reopening the viewer while a file is pending.

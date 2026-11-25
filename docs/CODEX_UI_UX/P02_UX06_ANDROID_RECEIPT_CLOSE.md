# UX-06 follow-up | Close Android receipt viewer during download

**Medium severity for the reopen flow.** In the Chromium browser adapter, closing the viewer dismisses the modal. Reopening it while the prior download is pending shows enabled file buttons, but selecting a different receipt produces **A file is already downloading.** The requested file starts only after the old request settles and the user selects it again. A delayed completion also creates one image and object URL in the detached modal. The reopened viewer stays visually empty until retry. The successful retry replaces the object URL and the final Close revokes it.

## Reproduction

1. On Synthetic Plot, open the confirmed **Synthetic hardware** entry and select **View Windows receipts** (`#dPcFiles`).
2. Select `synthetic-delayed.png`. The test fixture holds its only chunk. Observe **Downloading 1 of 1…**.
3. Select **Close**, reopen receipts from the same entry, then select `synthetic-valid.png` while the original chunk remains held.
4. Release the old chunk. Inspect the active modal and the fixture's detached modal reference. Select the valid file again and close after the preview renders.

The production renderer at `93eaff01960aaf100a8b33d3d899e3c8eacf5a22` uses a shared download flag across sheets. The browser harness controls the read-only chunk responses, records DOM and object URL behavior, and uses only an isolated in-memory register. [Sheet lifecycle](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/android/src/main.js#L22-L26) · [Download and preview lifecycle](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/android/src/main.js#L439-L499)

## Results

Chromium 159.0.8154.6 with `platform.web.js`, 360/392/412 × 850, light and dark. **18 PASS, 12 FAIL**, zero external requests. No actual Android device or Windows download service participated.

| Check | Expected | Actual | Result |
| --- | --- | --- | --- |
| Close during download | Sheet dismisses | Sheet dismisses | 6 PASS |
| Select a different receipt in the reopened viewer | A new chunk request starts | Zero new requests and **A file is already downloading.** | 6 FAIL |
| Original completion stays out of the reopened viewer | No previous image in the active sheet | No image in the active sheet | 6 PASS |
| Original completion does not create a preview for the detached sheet | Zero detached images and active object URLs | One detached image and one active URL | 6 FAIL |
| Retry once the original operation finishes | The second file verifies and is the only active preview | Correct retry preview; final Close revokes its URL | 6 PASS |

| 392 × 850 evidence | Light | Dark |
| --- | --- | --- |
| Reopened viewer cannot start a new file | [Screenshot](evidence/android-receipt-close/reopen-while-first-pending-392-light.jpg) | [Screenshot](evidence/android-receipt-close/reopen-while-first-pending-392-dark.jpg) |
| Retry after first operation finishes | [Screenshot](evidence/android-receipt-close/second-file-after-retry-392-light.jpg) | [Screenshot](evidence/android-receipt-close/second-file-after-retry-392-dark.jpg) |

[Expected and actual results](evidence/android-receipt-close/results.json) · [Run log](evidence/android-receipt-close/results.log) · [Harness](evidence/android-receipt-integrity/check.cjs). Use the pinned Android directory, an output directory and `--close`. Exit 1 records the twelve failed acceptance checks.

## Review boundary

Scope pending UI state to the open viewer and ignore completions associated with a dismissed sheet. The existing provisional design already tests dismissal and clean reopen with synthetic timers. Extend device acceptance to repeat this sequence over direct and relay routes, and verify native Close/Back focus and exact file bytes. Preserve single active request behavior within a viewer and review transport cancellation with OpenCode before planning integration. P03-M11-N03 remains TODO and P02-M02-N04 remains BLOCKED_ENV. [Receipt selection design](prototypes/quiet-precision-2/receipt-selection/README.md) · [Initial UX-06 evidence](P02_UX06_ANDROID_RECEIPT_PREVIEW.md)

The linked provisional viewer now includes a waiting state that starts a reopened selection automatically after the prior synthetic request settles. The prototype keeps single-file transport and late-completion isolation in the acceptance criteria.

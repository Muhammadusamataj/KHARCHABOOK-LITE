# Sequential Windows receipt selection | Quiet Precision 2.0

Provisional Android viewer design for [UX-06](../../../P02_UX06_ANDROID_RECEIPT_PREVIEW.md) and its [close-during-download follow-up](../../../P02_UX06_ANDROID_RECEIPT_CLOSE.md).

Open the [standalone HTML](index.html) and select **View Windows receipts**. Select **hardware-receipt.png** to view a valid synthetic receipt. To try recovery, close during its check, reopen the viewer and choose **delivery-slip.png**. The new selection waits for the previous download to finish, then checks automatically. The old completion never updates the reopened viewer. The selected delivery slip then shows a simulated integrity error.

| 392 × 850 | Light | Dark |
| --- | --- | --- |
| First receipt verified | [Screenshot](verified-first-392-light.jpg) | [Screenshot](verified-first-392-dark.jpg) |
| Second receipt fails, previous image removed | [Screenshot](second-file-failed-392-light.jpg) | [Screenshot](second-file-failed-392-dark.jpg) |
| New selection queued in a reopened viewer | [Screenshot](queued-after-reopen-392-light.jpg) | [Screenshot](queued-after-reopen-392-dark.jpg) |

## Browser tests

**36/36 passed** on Chromium 159.0.8154.6 across 360, 392 and 412 px in light and dark. All six scenarios ran in each configuration.

1. Open via the entry, focus the first file, select it by keyboard and show a preview after verification.
2. Select the second file, remove the first preview immediately and announce the failure with the selected filename.
3. Switch files during verification. The current selection waits, then advances without rendering the previous result.
4. Close during verification with Escape. Focus returns to the entry button and a reopened viewer starts clean.
5. Reopen while the previous download is still active. A new selection automatically moves from waiting to checking, with focus retained.
6. Close while the next selection is queued. Reopening clears that selection and leaves the viewer empty.

Document overflow, JavaScript errors and external requests were also checked. [Per-case results](results.json) · [Playwright harness](check.cjs)

The prototype serializes synthetic checks. It demonstrates recovery without depending on transport cancellation. Exact receipt bytes, relay behavior and physical Android focus/gesture behavior remain product acceptance work. Owner approval is pending. P03-M11-N03/N04 remain TODO and P02-M02-N04 stays BLOCKED_ENV.

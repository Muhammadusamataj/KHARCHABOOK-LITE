# Sequential Windows receipt selection | Quiet Precision 2.0

Provisional Android viewer design for [UX-06](../../../P02_UX06_ANDROID_RECEIPT_PREVIEW.md). Open the [standalone HTML](index.html), select **View Windows receipts**, then select **hardware-receipt.png** followed by **delivery-slip.png**. The first synthetic receipt verifies. Selecting the second file immediately clears the previous image and announces the new filename. The failed second file leaves an explicit integrity error and an empty preview.

| 392 × 850 | Light | Dark |
| --- | --- | --- |
| First receipt verified | [Screenshot](verified-first-392-light.jpg) | [Screenshot](verified-first-392-dark.jpg) |
| Second receipt fails, previous image removed | [Screenshot](second-file-failed-392-light.jpg) | [Screenshot](second-file-failed-392-dark.jpg) |

## Browser tests

**24/24 passed** on Chromium 159.0.8154.6 across 360, 392 and 412 px in light and dark. Each configuration exercised four sequences.

1. Open via the entry, focus the first file, select it by keyboard and show its preview only after verification.
2. Select the second file, remove the first preview immediately, keep focus on the selected button and announce the filename with the failure.
3. Switch files quickly during verification and ignore the earlier response.
4. Close during verification with Escape, reopen to a clean viewer and restore focus to the entry button.

The harness also checks for document overflow, JavaScript errors and external requests. [Per-case results](results.json) · [Playwright harness](check.cjs)

The confirmations are simulated in this prototype. The actual pinned renderer evidence and SHA-256 test are recorded separately in UX-06. Owner approval and Android-native reproduction remain pending. P03-M11-N04 stays TODO and P02-M02-N04 stays BLOCKED_ENV.

# P02-M13-N04 — spinner and false-success runtime sub-audit

**Executed 2026-11-24. Result: 15 PASS / 1 FAIL across 16 isolated Chromium cases. Formal P02-M13-N04 remains open.**

## Provenance

Pinned source `93eaff01960aaf100a8b33d3d899e3c8eacf5a22`: [Windows download](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L1830-L1848), [Windows toast](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L2194-L2209), [Android barHtml](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/android/src/main.js#L42-L57). Copied function bodies executed in real headless Chromium **144.0.7559.96**, Linux x86_64, Playwright. Stubbed `api`, `fetch`, `engine.state`, `store.counts`, icon/escaping helpers and timestamp formatting. Intercepted browser anchor click; no actual PDF download, backend, physical device, native WebView or Windows installation involved. Original local JSON output SHA-256: `04b3ead353cd7b9fac0546c1eef4432706a7ab6f3e401b86fb4d951ee1e6f584`. The table below is a transcription of actual observations, not the original JSON byte stream.

| Case | Observed | Result |
|---|---|---|
| Desktop export pending | Preparing PDF statement…; spinner true; no success | PASS |
| Desktop export resolve | Saved to Downloads; spinner false; no error (stub returned success) | PASS |
| Desktop export reject | Disk full; spinner false; error true | PASS |
| Remote HTTP 503 | Service unavailable; error; no download; no spinner | PASS |
| Remote offline | Can't reach KharchaBook; error; no download | PASS |
| Remote HTTP 200 containing HTML | **PDF statement saved to Downloads**, attempted filename demo.pdf; no error | **FAIL** |
| Browser preview mode | Explicit browser-preview disclaimer; no download | PASS |
| Android unpaired | Not paired with a computer | PASS |
| Android busy | Syncing…; Sync now disabled | PASS |
| Android progress | Sending receipt; Sync now disabled | PASS |
| Android failed item | Needs attention; failure count visible | PASS |
| Android offline pending | Saved locally · waiting for connection; count visible | PASS |
| Android offline no pending | Computer unavailable | PASS |
| Android waiting edits | Waiting to sync; edit count visible | PASS |
| Android never synced | Ready to sync; Last sync never | PASS |
| Android successful state | Synced to Windows; synthetic last sync displayed | PASS |

## New UX-10 — false PDF success when malformed response has HTTP 200

**Conditional browser-reproduced defect**: the isolated pinned remote export client accepts any OK response without validating that the body is a PDF, invokes a download and reports a saved PDF. Injected response was status 200, content-type text/html, filename demo.pdf, body `<html>Login required</html>`. The anchor call was intercepted. This **does not establish that the actual KharchaBook server ever emits this response**, that an incorrect file was saved in production, or that a valid export is broken. Proposed priority P2 for robustness, subject to integrated reproduction.

Acceptance: validate expected response type and actual PDF/XLSX artifact before success; return clear error on unexpected payload, preserve cancellation/retry, never claim user download complete before evidence supports it. Test real server auth/expiry/error paths and actual output bytes in a disposable fixture; preserve financial totals, dates, original attachment content and source records.

## Remaining gate

M13-N04 covers additional full-app and native status surfaces; this isolated test is a useful sub-audit, not evidence of complete acceptance. No changes to task counts, product source, production books, signing, releases or installation. Native phone, Edge and competitive novice tasks remain separate gates.

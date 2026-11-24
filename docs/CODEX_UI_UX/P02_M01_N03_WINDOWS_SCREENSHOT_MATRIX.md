# P02-M01-N03 | Windows register screenshot matrix

**64/64 Chromium checks PASS.** This matrix captures the pinned Windows 2.7.11 renderer from [`93eaff01960aaf100a8b33d3d899e3c8eacf5a22`](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/commit/93eaff01960aaf100a8b33d3d899e3c8eacf5a22). Chromium 159.0.8154.6, Windows host, Playwright 1.65.1, device pixel ratio 1, 800 px viewport height, motion reduced. Run date 2026-11-24 PKT.

The loopback test server used a fresh disposable data directory. Each register type had separate fixtures with 0, 6 and 360 synthetic entries. Dense examples include long descriptions, adjustments and seven-digit amounts. The error case intercepted the first ledger request with a synthetic HTTP 503, captured the real error UI, then verified Try Again returned to six rows. This exercised application rendering and retry through the normal UI.

- All 64 frames show the expected state and computed color scheme, with document width equal to the requested viewport. Dense states rendered the desktop rows and the mobile 300-card cap as applicable. The Earlier entries control was visible in all dense card cases. All 16 error cases recovered after the second ledger request.
- GitHub links below show individual JPEG previews. The original PNGs were captured at the listed viewport dimensions, and the [machine-readable manifest](evidence/n03/manifest.json) carries both PNG and JPEG SHA-256 hashes, the exact source SHA and observed layout/state metrics per case.
- Edge-specific capture remains `BLOCKED_ENV` due to the earlier process launch failure. The matrix result is Chromium only. Local server logs included connection-abort noise during navigation/window placement; browser assertions recorded no uncaught page errors.
- **UX-04 remains an open regression finding.** Browser Back from either register leaves New Expense open over Registers. This issue was reproduced at this same source commit in N02. [Regression evidence and reproduction](P02_M01_N02_WINDOWS_RUNTIME.md#ux-04--browser-back-leaves-a-stale-expense-editor--p02-m01-n02).

[Capture harness](evidence/n03/capture-windows-n03.cjs)

| Test ID | Register | State | Viewport | Theme | Source | Result | Screenshot |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `N03-plot-empty-480-light` | Plot | empty | 480 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-empty-480-light.jpg) |
| `N03-plot-populated-480-light` | Plot | populated | 480 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-populated-480-light.jpg) |
| `N03-plot-dense-480-light` | Plot | dense | 480 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-dense-480-light.jpg) |
| `N03-plot-error-480-light` | Plot | error | 480 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-error-480-light.jpg) |
| `N03-general-empty-480-light` | General | empty | 480 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-empty-480-light.jpg) |
| `N03-general-populated-480-light` | General | populated | 480 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-populated-480-light.jpg) |
| `N03-general-dense-480-light` | General | dense | 480 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-dense-480-light.jpg) |
| `N03-general-error-480-light` | General | error | 480 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-error-480-light.jpg) |
| `N03-plot-empty-480-dark` | Plot | empty | 480 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-empty-480-dark.jpg) |
| `N03-plot-populated-480-dark` | Plot | populated | 480 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-populated-480-dark.jpg) |
| `N03-plot-dense-480-dark` | Plot | dense | 480 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-dense-480-dark.jpg) |
| `N03-plot-error-480-dark` | Plot | error | 480 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-error-480-dark.jpg) |
| `N03-general-empty-480-dark` | General | empty | 480 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-empty-480-dark.jpg) |
| `N03-general-populated-480-dark` | General | populated | 480 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-populated-480-dark.jpg) |
| `N03-general-dense-480-dark` | General | dense | 480 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-dense-480-dark.jpg) |
| `N03-general-error-480-dark` | General | error | 480 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-error-480-dark.jpg) |
| `N03-plot-empty-768-light` | Plot | empty | 768 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-empty-768-light.jpg) |
| `N03-plot-populated-768-light` | Plot | populated | 768 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-populated-768-light.jpg) |
| `N03-plot-dense-768-light` | Plot | dense | 768 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-dense-768-light.jpg) |
| `N03-plot-error-768-light` | Plot | error | 768 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-error-768-light.jpg) |
| `N03-general-empty-768-light` | General | empty | 768 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-empty-768-light.jpg) |
| `N03-general-populated-768-light` | General | populated | 768 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-populated-768-light.jpg) |
| `N03-general-dense-768-light` | General | dense | 768 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-dense-768-light.jpg) |
| `N03-general-error-768-light` | General | error | 768 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-error-768-light.jpg) |
| `N03-plot-empty-768-dark` | Plot | empty | 768 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-empty-768-dark.jpg) |
| `N03-plot-populated-768-dark` | Plot | populated | 768 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-populated-768-dark.jpg) |
| `N03-plot-dense-768-dark` | Plot | dense | 768 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-dense-768-dark.jpg) |
| `N03-plot-error-768-dark` | Plot | error | 768 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-error-768-dark.jpg) |
| `N03-general-empty-768-dark` | General | empty | 768 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-empty-768-dark.jpg) |
| `N03-general-populated-768-dark` | General | populated | 768 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-populated-768-dark.jpg) |
| `N03-general-dense-768-dark` | General | dense | 768 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-dense-768-dark.jpg) |
| `N03-general-error-768-dark` | General | error | 768 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-error-768-dark.jpg) |
| `N03-plot-empty-1280-light` | Plot | empty | 1280 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-empty-1280-light.jpg) |
| `N03-plot-populated-1280-light` | Plot | populated | 1280 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-populated-1280-light.jpg) |
| `N03-plot-dense-1280-light` | Plot | dense | 1280 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-dense-1280-light.jpg) |
| `N03-plot-error-1280-light` | Plot | error | 1280 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-error-1280-light.jpg) |
| `N03-general-empty-1280-light` | General | empty | 1280 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-empty-1280-light.jpg) |
| `N03-general-populated-1280-light` | General | populated | 1280 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-populated-1280-light.jpg) |
| `N03-general-dense-1280-light` | General | dense | 1280 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-dense-1280-light.jpg) |
| `N03-general-error-1280-light` | General | error | 1280 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-error-1280-light.jpg) |
| `N03-plot-empty-1280-dark` | Plot | empty | 1280 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-empty-1280-dark.jpg) |
| `N03-plot-populated-1280-dark` | Plot | populated | 1280 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-populated-1280-dark.jpg) |
| `N03-plot-dense-1280-dark` | Plot | dense | 1280 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-dense-1280-dark.jpg) |
| `N03-plot-error-1280-dark` | Plot | error | 1280 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-error-1280-dark.jpg) |
| `N03-general-empty-1280-dark` | General | empty | 1280 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-empty-1280-dark.jpg) |
| `N03-general-populated-1280-dark` | General | populated | 1280 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-populated-1280-dark.jpg) |
| `N03-general-dense-1280-dark` | General | dense | 1280 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-dense-1280-dark.jpg) |
| `N03-general-error-1280-dark` | General | error | 1280 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-error-1280-dark.jpg) |
| `N03-plot-empty-1440-light` | Plot | empty | 1440 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-empty-1440-light.jpg) |
| `N03-plot-populated-1440-light` | Plot | populated | 1440 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-populated-1440-light.jpg) |
| `N03-plot-dense-1440-light` | Plot | dense | 1440 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-dense-1440-light.jpg) |
| `N03-plot-error-1440-light` | Plot | error | 1440 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/plot-error-1440-light.jpg) |
| `N03-general-empty-1440-light` | General | empty | 1440 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-empty-1440-light.jpg) |
| `N03-general-populated-1440-light` | General | populated | 1440 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-populated-1440-light.jpg) |
| `N03-general-dense-1440-light` | General | dense | 1440 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-dense-1440-light.jpg) |
| `N03-general-error-1440-light` | General | error | 1440 × 800 | light | `93eaff0` | PASS | [View](evidence/n03/general-error-1440-light.jpg) |
| `N03-plot-empty-1440-dark` | Plot | empty | 1440 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-empty-1440-dark.jpg) |
| `N03-plot-populated-1440-dark` | Plot | populated | 1440 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-populated-1440-dark.jpg) |
| `N03-plot-dense-1440-dark` | Plot | dense | 1440 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-dense-1440-dark.jpg) |
| `N03-plot-error-1440-dark` | Plot | error | 1440 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/plot-error-1440-dark.jpg) |
| `N03-general-empty-1440-dark` | General | empty | 1440 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-empty-1440-dark.jpg) |
| `N03-general-populated-1440-dark` | General | populated | 1440 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-populated-1440-dark.jpg) |
| `N03-general-dense-1440-dark` | General | dense | 1440 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-dense-1440-dark.jpg) |
| `N03-general-error-1440-dark` | General | error | 1440 × 800 | dark | `93eaff0` | PASS | [View](evidence/n03/general-error-1440-dark.jpg) |

# P02 | Windows synthetic visual evidence

Baseline `93eaff01960aaf100a8b33d3d899e3c8eacf5a22` (Windows source version 2.7.11). Captured 2026-11-23 UTC / 2026-11-24 PKT. Windows host, Python 3.12.10, Node 22.17.0, Playwright 1.65.1, Chromium headless. These are app browser captures. Native Windows and Android acceptance are separate.

- [Light contact sheet](evidence/windows-light-contact.jpg) · SHA-256 `1b65ad7e5257555d7c1a6fb1dfb12351580aa64cc78c95ae5043bd67333bb316`
- [Dark contact sheet](evidence/windows-dark-contact.jpg) · SHA-256 `0957d03cebe76dec03b0e377a37007a8b5a3a76193b1b5546850ed75c62247e3`

## Capture run

Used the pinned `android/test/server.py` for a loopback-only Windows server and a newly created `KHARCHABOOK_HOME` under the dedicated J: audit temp directory. The runner validated that resolved directory before sending fixture requests. The pinned `windows/tests/qp_visual_capture.cjs` seeded one project register and one General register with three synthetic project expenses (Bricks delivery, Cement delivery, Foundation labour). Set `QP_DISPOSABLE=1`, `QP_PHASE=before`, and `QP_BROWSER_CHANNEL=chromium`. The runner used separate fresh browser pages for light and dark.

Chromium run exited 0 with 22 captures across 11 states at 1280 × 800: Dashboard, Plot register, Entry Preview, Add Expense, Project Budget, Contractors, Construction Schedule, Project File, Needs Attention sheet, Reports and General Settings. The shared script asserted no page errors and no document width overflow at 1280 in these captured states. Both Reports images show the report setup and a pending preview, so completed preview remains unverified. The server logged a localhost connection abort on a window placement write during navigation. The capture assertions still completed. An earlier Edge run exited 1 during browser launch with a closed target and a Crashpad pipe error. Mark Edge-specific capture `BLOCKED_ENV`; Chromium evidence remains valid for its platform.

## Targeted visual accessibility run

Opened the visible Add button with Enter after Playwright focused it, inspected the expense sheet, then closed with Escape. Ran four widths at 800 px height in both themes using a second independent synthetic register. The measurement run exited 0.

| Measurement | Result |
| --- | --- |
| Add-button focus state | Computed `:focus-visible` and solid 2 px outline at all eight theme/width combinations |
| Entry and Escape | Description received focus, and Escape returned focus to the trigger in all eight |
| Horizontal geometry | Document width matched viewport and sheet fit horizontally at 480, 768, 1280 and 1440 |
| Save & New initial placement | Button bottom was below the viewport at 480 and 768; inside at 1280 and 1440. Scroll and keyboard reachability need dedicated verification. |
| Sampled text contrast, light / dark | Save & New 14.62 / 11.72, description typed text 16.83 / 15.63, amount typed text 14.68 / 12.28. This sample excludes placeholder, focus outline color and unmeasured states. |
| Trial Balance help | Both themes rendered the all-clear wording identified by UX-03. Its effect on user interpretation remains provisional. |

Coverage is partial for P02-M07, M10, M11 and M12. The screen inventory still needs General register capture, accounting states, errors, the full modal matrix, keyboard tab order and zoom, and Android renderer/native evidence. Android system Back and TalkBack reproduction for UX-01 and UX-02 is `BLOCKED_ENV` until an authorized disposable physical device is available. No production financial data, production installation or signing assets were used.

[Windows report typography evidence](P02_WINDOWS_REPORT_TYPOGRAPHY.md) adds long-label truncation, effective-width reflow and tabular numeral measurements for the report builder.

# P02-M01-N02 | Windows control audit and runtime evidence

**Audit evidence complete for the requested Chromium matrix.** Tested Windows 2.7.11 at `93eaff01960aaf100a8b33d3d899e3c8eacf5a22` in an isolated loopback server using disposable synthetic Plot and General registers. Pinned application files were used as shipped in that commit. The browser suite ran 60 assertions: 58 PASS and 2 FAIL. The failures are reproduced product behavior, recorded as UX-04 below. Edge remains `BLOCKED_ENV` because the browser process closed before testing.

- [Per-test evidence log](evidence/windows-n02-results.jsonl) records expected behavior, actual results, selector, PASS/FAIL and screenshot filename where applicable.
- [Screenshot contact sheet](evidence/windows-n02-results.jpg) shows both Back failures and receipt opens. The local evidence bundle contains all 22 original PNGs and the test log. Contact sheet SHA-256 `dc7b7bb701107dd0531a38c9cc9b4af0572cefc0cff6aa9b2a1283ca0cfb253c`.
- [Runtime test script](evidence/check-windows-n02.cjs) and [source control map](P02_M01_N02_WINDOWS_CONTROLS.md).

## Source counts and rendered counts

| Measurement | Result |
| --- | --- |
| [Source index](P02_WINDOWS_CONTROL_INDEX.csv) | 1,796 source occurrences across 14 Windows templates/modules. This includes markup and bindings. |
| [Rendered inventory](P02_WINDOWS_RENDERED_CONTROLS.csv) | 822 distinct visible DOM elements across 35 isolated screen/menu states in Chromium at 1280 × 800. Each DOM node was counted once per state, so shared controls can appear in different states. This captures label hints and disabled state for the seeded case. |
| Register controls | Plot 26, General 22 in the view. Tools had 29 distinct actions for Plot and 27 for General. Both row menus had 4. The Plot Tools menu added Project Budget and Contractor Agreements. |
| Other rendered states | 6 primary views, 8 Settings sections, 15 Accounts sections. Report setup was sampled separately from generated report output. |

## Expected and actual behavior

| Test scope | Expected | Actual and result |
| --- | --- | --- |
| Rendered control census | Route markers for the sampled states are visible, and the browser has no uncaught page errors. | 35 states emitted control records. Zero census probe failures and zero page errors. PASS. |
| Add Expense layout, focus and clipping | Register and sheet fit horizontally. Save, Cancel and Save & New can scroll into view and receive pointer hits. Text contrast of sampled controls is at least 4.5. | PASS in 16 combinations (Plot/General, light/dark, 480/768/1280/1440 × 800). No document or sampled control horizontal clipping. The Add trigger had a visible 2 px solid outline and Enter focused Description. Footer controls were reachable after scrolling. |
| Text contrast sample | At least 4.5:1 on the measured expense sheet controls. | PASS. Light/dark: Description 16.83/15.63, Amount 14.68/12.28, Save & New 14.62/11.72, Save 5.18/6.59, Cancel 14.62/11.72. Ratios use computed text and solid backgrounds. Focus ring contrast and placeholder contrast were outside this sample. |
| Escape and keyboard focus loop | Escape closes the editor and restores its trigger. Tab and Shift+Tab wrap at each end of the sheet. | PASS. Escape and focus return in all 16 combinations. Forward and backward Tab wrapping passed for both registers at 1280 light. |
| Tools and row menus | Tools opens from keyboard, Down moves focus, Escape restores opener, Plot-only actions are restricted. Row menu restores its trigger on Escape. | Tools PASS in all 16 combinations. Both row menus passed ArrowDown/Escape focus return in the 1280 census. |
| Cancel | A filled form closes and leaves saved row IDs unchanged. | PASS in both registers at 1280 light. Count stayed 1 → 1; focus returned. |
| Save and receipt | Save creates a single row and attaches the exact receipt bytes. Viewer loads the image, Original/Fit works and Escape restores opener. | PASS in both registers at 1280 light. Count 1 → 2, amount Rs 91, one attachment. Input and served SHA-256 both `f4d54931907e336523a1f934a6d532ddd12e1edfdefbce4674d0b91d731c98ba`. Download control was visible. |
| Breadcrumb and Accounts Back | Back after the directory breadcrumb or Trial Balance restores the same register. | PASS for both register IDs at 1280 light. |
| Browser Back with New Expense open | Registers renders and the prior overlay closes. | **FAIL in both registers.** The Registers heading rendered while the New Expense overlay remained visible. See UX-04. |

## UX-04 · Browser Back leaves a stale expense editor · P02-M01-N02

**Reproduce:** Registers → synthetic Plot or General → Add Expense → browser Back. Wait until the Registers heading renders. Chromium, light, 1280 × 800. Both runs reproduced the overlay staying open.

**Severity:** Medium. The editor visually outlives its register view. A user may have difficulty telling which register the form belongs to. Further saves after Back were outside this observation.

**Source:** `popstate` calls `flushDeletes()` and `render()`; normal `go()` calls `closeSheet(true)` before navigation. The sheet host is independent of the main view. [windows/static/app.js:155](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L155) · [windows/static/app.js:188](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L188) · [windows/static/app.js:2151](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L2151) · [windows/static/index.html:40](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/index.html#L40)

**Proposed review:** Agree on clean/dirty Back behavior before changing it. Preserve selected register, unsaved data handling, error state and focus return. Regression checks should cover Escape, cancel, pending receipts and nested sheets. UX-01, UX-02 and UX-03 remain provisional assessments.

## Reproduction and scope

Archived Windows and Android source at the baseline. Start the pinned `android/test/server.py <windows-source> 127.0.0.1` under a dedicated temporary root with `TEMP` and `TMP` pointing to it. Verify the server reports a fresh `KHARCHABOOK_HOME` under that root before running the harness. Set `QP_URL` to the reported loopback port, `QP_DISPOSABLE=1`, `QP_PLAYWRIGHT` to the Playwright package, `KB_N02_RECEIPT` to a synthetic PNG and `KB_N02_IMAGES` to an isolated evidence folder. Run the linked Node script and stop the server with `quit`. Windows host, Python 3.12.10, Node 22.17.0, Playwright 1.65.1. The initial run logged 56 PASS and 2 FAIL. The final run added Tab/Shift+Tab, waited for the destination heading before observing Back, and exited 1 with 58 PASS and the 2 reproduced failures.

Exact row counts and screenshots refer to the seeded states. Rare conditional control states, the empty/populated/dense/error capture matrix, and full accessibility acceptance remain separate coverage. P02-M01-N03 is pending. P02-M01-N04 stays TODO until N03 is VERIFIED.

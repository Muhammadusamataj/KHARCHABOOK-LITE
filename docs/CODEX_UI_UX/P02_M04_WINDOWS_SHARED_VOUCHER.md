# Windows shared voucher and original receipt | P02 preparation

The pinned Windows 2.7.11 handlers saved two lines under synthetic voucher SYN-V701 and linked one shared original. **9 backend checks passed. In the pinned Chromium renderer, 14 passed and 2 failed.** The failed cases are the compact paperclip keyboard action in light and dark.

| Check | Expected and observed |
| --- | --- |
| Shared voucher and replay | Two lines, one purchase group. Repeating the same request returned the original line IDs. |
| Exact voucher search | `voucher:SYN-V701` found the two intended lines and excluded SYN-V7010 in both the backend matcher and rendered register. |
| Quantity, rate and discount | 24 bags at Rs 3,200 per 2 produced Rs 38,400. The separate Rs 5,000 line with 10% discount posted Rs 4,500. Shared subtotal Rs 40,600 and register closing Rs 55,100. |
| Open the original from either line | Both paperclips reached the same Shared Bill / Receipt sheet and the original viewer; the displayed image SHA-256 matched the synthetic PNG. Escape returned focus to View original bill. |
| Receipt ZIP and identity | The ZIP contains one PNG with exact original bytes. Voucher, rate basis, quantity, discount and posted amounts matched before and after receipt operations. |

## UX-10 · Compact paperclip does not activate with Enter

**Medium severity.** Keyboard users can focus the compact receipt control but cannot open its shared bill using Enter. In the Windows Plot register at 480 px, enter `voucher:SYN-V701` in Search entries, focus the first visible paperclip and press Enter. The focused element remained the SPAN and the dialog did not open in either theme. Clicking the same control opened the shared bill. At 1280 px the paperclip is a native button and Enter opened the dialog in both themes.

Use a native, separately focusable receipt button in the compact row. Preserve pointer activation, register filters and parent row behavior. Verify Enter, Space, accessible name, focus return and touch. [Compact and desktop source](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/app.js#L776-L801) · [Shared receipt routes and click handler](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/attach.js#L324-L397)

| Renderer evidence | Light | Dark |
| --- | --- | --- |
| Original from shared voucher, 480 × 850 | [Image](evidence/windows-shared-voucher/shared-original-480-light.jpg) | [Image](evidence/windows-shared-voucher/shared-original-480-dark.jpg) |
| Original from shared voucher, 1280 × 850 | [Image](evidence/windows-shared-voucher/shared-original-1280-light.jpg) | [Image](evidence/windows-shared-voucher/shared-original-1280-dark.jpg) |
| Focused paperclip after failed Enter, 480 × 850 | [Image](evidence/windows-shared-voucher/keyboard-paperclip-480-light.jpg) | [Image](evidence/windows-shared-voucher/keyboard-paperclip-480-dark.jpg) |

[Original synthetic receipt](evidence/windows-shared-voucher/synthetic-voucher-receipt.png) · [Backend cases](evidence/windows-shared-voucher/results.json) · [Renderer cases](evidence/windows-shared-voucher/renderer-results.json) · [Backend log](evidence/windows-shared-voucher/backend.log) · [Renderer log](evidence/windows-shared-voucher/renderer.log).

The backend harness uses real request handlers and a fresh workspace-local SQLite fixture. Its generated renderer response data and original file feed the Playwright browser harness. The renderer intercepts all requests. Run [fixture.py](evidence/windows-shared-voucher/fixture.py) with the pinned Windows directory, output directory and scratch directory. Set `QP_PLAYWRIGHT` and run [renderer.cjs](evidence/windows-shared-voucher/renderer.cjs) with the same output directory and the pinned `windows/static` directory. Renderer exit 1 records UX-10. Installed Edge, General voucher variants and native Android remain pending. P02-M04-N01–N04 remain TODO under sequential dependencies.

[Provisional compact receipt design](prototypes/quiet-precision-2/compact-receipt/README.md) demonstrates independent native buttons and nested focus return. Its 48 checks use the same synthetic original.

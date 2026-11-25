# Compact register | Keyboard-accessible shared receipt

Provisional Windows design addressing [UX-10](../../../P02_M04_WINDOWS_SHARED_VOUCHER.md). Open the [standalone prototype](index.html) and enter `voucher:SYN-V701`. Two rows share a receipt. Use Tab to move from a row's details button to its separate Receipt button, then Enter or Space. The shared sheet lists both transactions and the voucher total. **View original bill** opens the exact synthetic receipt from the baseline.

| 480 × 850 evidence | Light | Dark |
| --- | --- | --- |
| Receipt keyboard focus | [Screenshot](receipt-keyboard-focus-480-light.jpg) | [Screenshot](receipt-keyboard-focus-480-dark.jpg) |
| Original file viewer | [Screenshot](receipt-original-viewer-480-light.jpg) | [Screenshot](receipt-original-viewer-480-dark.jpg) |

The two controls in each row are native buttons with separate accessible names. The visible receipt button measures at least 44 × 44 CSS pixels. Escape closes the inner viewer first and focuses **View original bill**. The next Escape focuses the exact receipt button that opened the shared sheet. Entry details retain their own independent action and focus return.

## Verification

**48/48 synthetic Chromium checks passed** at 360, 480, 768 and 1280 px in light and dark. Tested exact voucher filtering, distinction between filtered total and register closing, Tab order, 3 px focus indication, Enter, Space, nested Escape, pointer behavior, document overflow and original image SHA-256. The embedded image hash matched the PNG generated and served by the pinned Windows handler fixture. These are standalone prototype controls. Touch, keyboard behavior in the integrated app, and Edge remain separate acceptance checks.

[Per-case results](results.json) · [Playwright harness](check.cjs) · [Pinned receipt baseline](../../../P02_M04_WINDOWS_SHARED_VOUCHER.md)

P03-M11-N03 remains TODO. Owner approval and P04 gates apply before integration.

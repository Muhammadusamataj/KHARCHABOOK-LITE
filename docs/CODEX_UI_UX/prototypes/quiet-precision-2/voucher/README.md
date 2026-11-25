# Multi-line voucher | Quiet Precision 2.0

Provisional Windows design for Plot and General registers. Open the [standalone preview](index.html) locally. It starts in the Plot voucher. Select **General · Home & Office** in the Register field to compare the compact amount-only layout.

| Register | Viewport | Light | Dark |
| --- | --- | --- | --- |
| Plot | 1280 × 900 | [Screenshot](voucher-plot-light-1280.jpg) | [Screenshot](voucher-plot-dark-1280.jpg) |
| General | 480 × 760 | [Screenshot](voucher-general-light-480.jpg) | [Screenshot](voucher-general-dark-480.jpg) |

## Interaction proposal

Keep the register, date and paper voucher number in the header. Preserve a typed voucher number across register selection. Use an editable grid at desktop widths and labeled line cards at compact widths. Plot exposes quantity, rate and rate basis. General uses direct amount entry. The footer keeps the draft total and save action visible while line items scroll.

The browser demonstration includes keyboard progression, Add/Remove line, an amount-based validation example, inline error focus, Cancel, Escape, focus return and a simulated save. The preview stores changes in page memory with synthetic records. Receipt handling, duplicate review, Undo and production-grade quantity/rate validation are outside this prototype. During integration, preserve those existing contracts and the register Tools action and V shortcut. [Source voucher editor](../../../../../windows/static/features.js#L715) · [Source product audit baseline](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/blob/93eaff01960aaf100a8b33d3d899e3c8eacf5a22/windows/static/features.js#L715).

## Evidence

Chromium 159.0.8154.6 passed 16 combinations of Plot/General, light/dark and 480/768/1280/1440 px. No measured horizontal clipping or document overflow. The focused field had a 3 px outline in both themes. The five sampled contrast ratios were 3.57–14.40:1 in light and 4.98–13.83:1 in dark. The checks also exercised keyboard save, draft math, validation and focus return and recorded zero external or mutating requests. [Runner](check.cjs) · [Results](results.log).

This is a Codex-built provisional design prepared while v0 access is pending. Formal P02/P03 statuses and P04 approvals are tracked separately. [Design tool workflow](../../../DESIGN_TOOL_HANDOFF.md) · [Owner review](../../../OWNER_REVIEW.md).

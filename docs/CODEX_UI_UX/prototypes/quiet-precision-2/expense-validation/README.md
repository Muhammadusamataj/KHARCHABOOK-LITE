# UX-05 | Interactive validation proposal

This optional owner-review prototype demonstrates persistent, field-linked correction text for empty Description, negative Amount and empty Date. It links each error with `aria-describedby`, exposes `aria-invalid`, moves focus to the first invalid field and clears the state when the value is corrected. The approved application parser will remain the source of validation behavior. The demo uses simplified sample validation and writes no records.

**24/24 Chromium checks passed** across Plot and General, light and dark, 480 and 1280 × 800. Every case exercised invalid submit, linked text, focus, correction and valid local feedback. The isolated browser observed zero mutation or external requests. Screen-reader announcement and application integration remain open.

To try it, open the HTML and select New expense. Enter a description and a negative amount, then choose Save. Correct the amount to see the message clear. All data is synthetic.

[Open or download interactive HTML](expense-validation-preview.html) · [Baseline UX-05 audit](../../../P02_UX05_EXPENSE_VALIDATION.md) · [Per-case checks](results.json) · [Harness](check.cjs)

![Light and dark validation preview](validation-preview.jpg)

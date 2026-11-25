# Expense submit | Pending and retry proposal

Provisional interaction slice. While a save attempt is pending, both Save and Save & New are disabled, the form exposes `aria-busy`, and a visible status says “Saving expense…”. A known pre-write failure retains Description, Amount and Date, enables both actions and returns focus to the originating action. The prototype has no expense storage or transport.

**8/8 Chromium cases passed** across Plot and General, 480/1280 × 800 and light/dark. Each case exercised both disabled controls, four synthetic repeat submit events during the same attempt, draft retention, focus return and one explicit retry, with zero mutation or external requests. The retry only represents a known simulated failure. It makes no assertion about an ambiguous lost reply or backend idempotency.

[Interactive HTML](expense-pending-preview.html) · [Per-case results](results.json) · [Prototype harness](check.cjs)

![Pending save prototype in light and dark](expense-pending-preview.jpg)

The separate pinned-source Windows harness [app-check.cjs](app-check.cjs) is prepared for disposable delayed success and a synthetic 503 before forwarding. The first actual app attempt stopped before its server reported a port. Windows denied the atomic replacement of the disposable J: fixture settings file (`settings.tmp` to `settings.json`, WinError 5). No app-level assertions or expense requests ran. Confirm the disposable environment's write access before retrying this separate acceptance work.

Formal P03 and P04 remain gated. The owner still needs to review the pending and retry wording. Screen-reader status announcement and real application behavior require separate verification.

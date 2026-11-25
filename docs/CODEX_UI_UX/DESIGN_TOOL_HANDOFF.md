# Design tool workflow | Review and integration boundaries

The owner proposed v0 for voucher, expense, ledger, report and dashboard UI exploration; MagicPath is optional for visual direction. The current PR #92 already contains reviewable Codex HTML baselines and verification evidence. [Owner review](OWNER_REVIEW.md)

## Design input and output

Start external exploration with the [synthetic v0 brief](V0_DESIGN_BRIEF.md). The brief contains mock records and interaction requirements only. Retain the exact reviewed design version and compare its route, label and control behavior against the baseline prototypes in PR #92. Use MagicPath only if a separate visual exploration would help settle a direction. This checkpoint created the brief and did not create or upload a v0 or MagicPath project.

## OpenCode handoff after approval

Package the approved visual change list, relevant screenshots, rendering contracts and regression evidence. Coordinate the integration owner and the exact Windows/Android source boundary in PR #92 and the shared tracker before production changes. OpenCode integration is a proposed handoff under the owner's workflow; exact ownership and scope still need confirmation at the applicable gate. Keep the existing local SQLite app, native Android companion, sign/amount semantics, backup/export formats, receipt integrity and sync behavior. A design prototype or generated frontend has no authority to change those contracts.

Formal statuses remain unchanged. P02-M02-N04 still needs authorized physical Android evidence, formal P03 review/approval remains open, and production P04 has not started.

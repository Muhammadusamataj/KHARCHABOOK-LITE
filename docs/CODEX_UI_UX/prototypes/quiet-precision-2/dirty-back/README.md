# UX-04 | Unsaved expense navigation prototype

**Proposal for owner review.** This standalone preview demonstrates a guard for Browser Back or the editor Back button. A clean form returns to the register. A dirty form asks whether to keep editing or discard the draft. Keep editing and Escape restore the last field and preserve values. Discard returns focus to the register heading. Browser Forward can open a fresh editor after explicit discard.

**Eight Chromium cases passed** across Plot and General, 480 and 1280 × 800, and both themes. Each case checked clean Back, dirty Back, Keep editing, editor Back, Escape, Discard, focus, and Forward. The fixture made zero write or external requests. The history strategy is illustrative and should be reviewed against application navigation before implementation.

[Interactive HTML](dirty-back-preview.html) · [Per-case results](results.json) · [Harness](check.cjs) · [Reproduced application behavior](../../../P02_UX04_DIRTY_BACK.md)

![Dirty expense navigation proposal in light and dark](dirty-back-preview.jpg)

Formal P03, native Android checks and P04 remain gated. Controlled app testing should also cover adjacent routes, attachment drafts and additional history navigation sequences.

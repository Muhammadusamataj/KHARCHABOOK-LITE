# Feature freeze (owner decision, 2026-11-24)

**No new features until the owner lifts this freeze in writing.** The app already has more features than it has proven. The next weeks are for making what exists correct, clear and trusted.

## Allowed
- **Bug fixes**, especially wrong numbers, data loss and crashes, each with a regression test.
- **Fixes for verified UI/UX problems** (the P1 items in the Codex P02 audit, PR #92), done inside the existing screens and style.
- **Tests, evidence, docs**, and releases of the above under the runbook and standing approval.
- **Read-only audits** (UI/UX, accounting, security).

## Not allowed
- New modules, screens, reports, settings or workflows, and new options on existing forms. The only exception is something the owner explicitly approves for a fix: the payroll "also add to register" option is approved, see below.
- Redesigns. Quiet Precision 2.0 stays a prototype until the freeze ends and the owner approves it, using real phone tests and new-user feedback.
- Starting P03/P04 production UI work, tax, multi-currency, purchase orders, stock valuation, user roles.

## Owner-approved freeze lift (2026-11-29) — 7 auto-accounting items

The owner lifted the freeze in writing for **these 7 items only**: "feature freez lift hata do no problem". The separate auto-accounting candidate is 2.7.30, following the published 2.7.29 data-safety release. Full runbook gates apply:
1. Entry-form head suggestion: as the description is typed, suggest the head in plain words ("Head: Construction Material lagta hai ✓"), one tap to accept.
2. Description → category + head in `static/assist.js`: extend the existing qty x rate parser to also suggest category and head.
3. Bulk "Approve all like this" for several pending categories (reuse the reviewed mapping endpoint).
4. Party suggest from history: when a name has a reviewed party mapping, suggest that party in the supplier field; never merge by name alone.
5. Bank statement line → book line "clear?" suggestion on an exact amount+direction match, keeping the review gate.
6. Daily "Needs Attention" digest: one line on Overview with counts of pending categories, paid-from choices and other checks.
7. Opening balance suggest: expose the existing reviewed opening-balance flow with a suggestion; still requires explicit owner review.

Non-negotiable: suggestions only, never auto-write; nothing guessed before review; never invent amount, cash/bank, party or voucher; no party merge by name; no tax, multi-currency, PO, roles or full stock valuation; no schema change unless separately approved. Full gates and stop-at-first-failure apply. A local `Windows-2.7.29-Candidate` worktree from another process exists; do not touch it.

## Owner-approved exception (2026-11-25)

- Optional per-entry expense `note` is approved by the owner in chat: "hn main chahata hu", scope "App + search (Recommended)". It was the first exception (shipped in 2.7.16 together with the owner-requested Add to Shared Bill). Allowed scope: add/edit expense form, Entry Preview, Change History, register search, backup/merge preservation and Windows↔phone sync. Excel/PDF layouts stay unchanged. This exception does **not** authorize a release, installer or live-data change.

- **AI Phase A ("smart entry help")** is approved by the owner in chat on 2026-11-25: "Phase A shuru karo". Allowed scope, Windows expense form only, no AI model and no download:
  1. read a picked receipt photo with the OCR built into Windows and offer amount / date / shop / bill number as suggestions the owner must apply;
  2. warn inline when an amount or rate is far outside the history for the same item;
  3. understand "Cement 50 bag @1250" in the description and offer qty / rate / amount.
  Nothing is saved, changed or posted automatically; one message per field, never duplicated; data never leaves the PC. Phases B (model manager) and C (model features) are NOT approved yet.

- **AI Phase A2 ("Ask KharchaBook" + item summary)** is approved by the owner in chat on 2026-11-25: "Item summary + Ask box", after a read-only review of the owner's own data showed the need (quantities written inside descriptions, e.g. steel/gera/bricks over many dates; a third of entries in Miscellaneous). Allowed scope: one Ask box (Ctrl+K and on Overview) that answers from the book itself, no AI model, no download: item totals/quantities/rate history across dates and registers, period and register filters, head (category) totals, plain explanations, a printable answer. Read-only: it never saves or changes data. One answer per question.

- **Android parity for smart entry help + "Paid to"** approved by the owner in chat on 2026-11-26: "Android 1.0.14" and, for the phone entry form, "hony chahiye yeh options bhi". Scope: description understanding and the unusual-amount note on the phone (same rules as Windows, offline, no model), a Settings switch, and an optional "Paid to" name sent as the existing supplier name. "Paid from" stays on Windows (it is an accounting choice the computer deliberately does not take from other devices). Automatic update checking on both apps is approved the same day: "auto update or auto check /download ka features hona chahiye both destop and android mn". Android 1.0.14 checks daily and notifies; Windows (next release) downloads in the background. Installing always needs the owner (Windows restart button, Android's own installer prompt).

- **Remaining plan approved in one go** by the owner in chat on 2026-11-26: "Android 1.0.15 ... ke baad baqi kaam complete krdo rukna ni", listing Android 1.0.15 receipt reading (ML Kit, on the phone), AI Phase B (model manager: checks the PC, suggests and downloads a model; fixed folder, existing download can be picked, never downloads twice), AI Phase C (local AI answers and accounting guide), Project Tools menu grouping, and stabilising timing-flaky tests. Each still ships only through the full runbook.

- **All gaps from the data review** approved by the owner in chat on 2026-11-25: "sary gaps hi bna do". Delivered in two releases, each under the full runbook:
  - 2.7.18 (understanding + cleanup): Ask box + item summary; printable/shareable answers; heads (categories) suggested automatically with a one-click review of Miscellaneous entries; data health in plain words with Fix buttons (zero amounts, transfers recorded as expenses, possible duplicates, entries without receipts).
  - 2.7.19 (people + money): a plain "Paid to" person on entries with per-person totals and installments (agreed / paid / remaining); money received and balance, transfers kept out of expenses; per-plot project picture (plot price + fees + construction, per head and month, against an estimate); monthly reminders offered from repeated entries.
  Rules for all: suggestions or reviewed actions only, never a silent change; every change is in History with undo; no accounting rule changes; one answer/message each; offline.

## Who is doing what (updated 2026-11-25)
- **Done by Claude and released:**
  - accounting audit fixes and payroll→register (2.7.12),
  - Windows UX fixes (2.7.12, 2.7.13),
  - Android receipt viewer (1.0.11),
  - roadmap closeout (414/448 VERIFIED).
- **Owner next:** see "Goal status — 2026-11-25" in `docs/MASTER_GOAL.md` (phone checklist, daily use feedback, accountant review).
- **OpenCode/Codex** (if used again): fix only what the owner reports, as small reviewed PRs under this freeze. Rerun the accounting audit scripts and the full runbook gates before any release.

## Order of work
1. Accounting audit fixes (Claude).
2. P1 UX fixes (Codex, reviewed by OpenCode).
3. The owner's phone checklist and 2–3 new-user tests.
4. Only then decide, with the owner, whether to lift the freeze.

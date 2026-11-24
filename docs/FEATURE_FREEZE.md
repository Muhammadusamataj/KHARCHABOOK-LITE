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

## Who is doing what
- **Claude** is fixing the 2026-11-24 accounting audit findings (`J:\KharchaBook_Dev\QA\Claude-Accounting-Audit-2026-11-24\ACCOUNTING_AUDIT.md`) on branch `claude/accounting-audit-fixes`. Other agents must **not** change these files until that work is merged: `inventory.py`, `payroll.py`, `accounting.py` (ledger), `cashbank.py`, `balancesheet.py`, `profitloss.py`, the aging functions in `payables.py`/`receivables.py`, and the related `static/*.js` lines.
- **Payroll → register** (owner decision: YES). A payroll payment or advance offers "Also add to register?", ticked by default, and creates one linked entry. It applies only to new payments and is never counted twice. Claude does this after the audit fixes.
- **OpenCode**: P01 safety items, release gates, and reviews of the fixes above.
- **Codex**: turn the P02 **P1** UX findings (UX-03, UX-04, UX-06a/b, UX-07, O-01) into small fixes inside the existing screens, with no redesign.

## Order of work
1. Accounting audit fixes (Claude).
2. P1 UX fixes (Codex, reviewed by OpenCode).
3. The owner's phone checklist and 2–3 new-user tests.
4. Only then decide, with the owner, whether to lift the freeze.

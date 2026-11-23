# Mandatory execution and permissions contract
## Status machine
TODO → IN_PROGRESS → VERIFIED (only with actual tests/evidence and commit SHA). TODO/IN_PROGRESS → FAILED, BLOCKED_OWNER, BLOCKED_ENV. Reopen verified task only if affected source/spec changed; retain historical evidence. Blocked owner/accountant actions cannot be silently self-approved.

## Evidence after EACH Pxx-Mxx-Nxx
Evidence note with: UTC date, base/main SHA and feature branch, exact source changes, synthetic fixture path+seed, actual commands and exit codes, relevant PASS/FAIL/SKIP, expected and actual result, financial invariant audit, SHA hashes where applicable, screenshots origin (browser/native), security/privacy check, PR link, next action. No run => no PASS.

## No-regression rules
Financial truth first. Preserve original voucher/date/ID and attachment SHA. No invented journal/cash-bank/payment/opening balance/category. Journal debit=credit; Windows authoritative. Android `rows` and `local` separate, op_id immutable; exact source-backed read-only summaries. Existing Excel export layout, receipt links, history, search/selection, backup/restore/merge, offline sync and signed updater cannot regress.

## Safety boundaries
NO test or migration on `I:/KharchaBook_Data`, `C:/Users/abc/KharchaBookLite` junction or installed app in `I:/KharchaBook Lite`. No unapproved production Vivo data/installation. Synthetic fixtures and build/temp on J:, C: >=3GB before Sandbox. No Android emulator, no key content/release secrets/screenshots of real books in Git. No unlimited bulk filesystem deletion.

## Decision and release hierarchy
Latest explicit owner authorization > verified current code and public signed feed > current docs > old dated handoffs. PR #74 body includes later hold-lift, while old tracker says HOLD: reconcile before release. Signing/publication allowed ONLY when applicable standing approval and exact current release runbook test/sequence/Sandbox/signature gates are satisfied. Production installation remains user-controlled via existing update UI and OS confirmation; do not force unattended installation. Changing major navigation, financial semantics, schema, tax/multicurrency/PO/full valuation/roles or real phone test needs explicit applicable approval. A failed critical gate => STOP and report.

## Phase and micro gates
P00 baseline; P01 safe finance/sync; P02 complete screen audit; P03 owner-reviewed design freeze; P04 small reversible implementation; P05 full QA and repeated incremental releases. A blocked external acceptance is not PASS; independent safe audit/design tasks can advance if explicitly nondependent and logged. Apply P05 release gates at EVERY candidate even if overall P05 phase not complete.

## Progress visibility
Every verified nano: push ledger/evidence + SHA in a small PR/commit; every micro: concise Roman Urdu progress and test count; each phase: GO/NO-GO with exact blocked dependencies. Use reviewer and current branch diff. Never weaken old tests for green signal or say 100% without evidence. OpenCode must be actually invoked/running for continuous operation.

# KharchaBook master goal

Owner direction recorded on 2026-11-19.

## Mission

After completing the current approved update, develop KharchaBook into a fuller accounting application with QuickBooks-like functional coverage. Keep KharchaBook's own Quiet Precision interface and improve usability as needed. Prioritize working accounting functionality before further visual redesign.

## Current delivery comes first

Complete and verify the existing approved Windows integration and account/party ledger update before starting the expanded roadmap. Reconcile the current branch, PR and release status from actual source. Preserve the original feature branches and work in progress. OpenCode is handling account/party ledger development and Kiro owns Android acceptance and Android-specific fixes. Coordinate through the handoff before touching their work.

## Accounting roadmap

The first functional foundation is an automatically coded Chart of Accounts, stable party identities, account and party ledgers, balanced journal postings, reviewed opening balances, and audit-safe corrections.

Extend that foundation into supplier bills and payments, customer invoices and receipts, partial payments, credits, advances, cash/bank accounts and transfers, reconciliation, trial balance, profit and loss, balance sheet and project reporting. This is the product direction. Detailed acceptance and implementation batches must distinguish existing functionality from missing functionality before each change.

Historical records with ambiguous account classification or payment sources require review. Do not infer revenue, cash, capital or balancing entries from expense-register totals. Every account ledger must reconcile with its journal source, and every bill/payment must be counted once.

## Preserve the product

Keep fast expense capture, existing Plot and General registers, original voucher references, quantity/rate basis, discounts, receipts, documents, search, exports, backup/recovery, offline operation, permissions and signed updates. Preserve Windows authority and compatible Android workflows as approved.

Use isolated development and disposable data. Live data is physically under I:/KharchaBook_Data and the C:/Users/abc/KharchaBookLite path is a junction. Never treat either as test storage. Preserve original financial IDs, dates, timestamps, balances, attachment bytes, recovery archives and signing keys.

Continue small verified commits and private GitHub progress updates. Distinguish implemented, tested, packaged, signed, published, installed and owner-confirmed states. Schema changes require verified pre-migration backups and recovery tests. Merge, signing, publication and live installation follow the owner's applicable authorization.

## Completion

The current update and the later accounting roadmap have separate acceptance gates. No percentage or completion claim follows from this mission change alone. Reconcile requirements and test evidence before closing milestones. The older expense-book mission remains historical context.

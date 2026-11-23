# Code and tests: map before editing
| Domain | Main paths | Principal invariant |
|---|---|---|
| Desktop UI | windows/static/app.js; app.css; index.html; analysis.js | Quick entry, exact search, correct filtered/selected sums |
| Payables/receipts | windows/payables.py; static/payables.js; static/attach.js | Original bill receipt SHA, one real settlement |
| DB/history | windows/store.py; attachments.py | Immutable identities, safe corrections and history |
| Professional reports | windows/accounting.py; trialbalance.py; profitloss.py; balancesheet.py; projectreport.py; static/accounting.js | Balanced journals and source-derived totals |
| Backup/restore/merge | windows/backup.py | Verified restore and preserved attachments |
| Windows sync | windows/sync.py; insights_snapshot.py | Authenticated sealed protocol, Windows authoritative |
| Windows updater | windows/packaging/; windows/updates.py | Signed live+1, Sandbox rollback |
| Android UI | android/src/main.js; android/www/app.css | Offline entry, 4 read-only insights, pairing and status |
| Android store/sync | android/src/core/store.js; sync.js; insights.js | Separate rows/local, fixed op ID, stale provenance |
| Android native updater/files | android/src/platform.js; core/update.js; android/tools/ | Exact SHA, certificate continuity |
| Existing tests | windows/tests/; android/test/run.mjs; screens.mjs | Preserve old test assertions and new contracts |
| Release/approval | docs/RELEASE_RUNBOOK.md; docs/ANDROID_SYNC_ACCEPTANCE.md; AGENTS.md | Mandatory gates and explicit permissions |
Check actual source/current test names before execution; historical docs may show superseded names or versions.

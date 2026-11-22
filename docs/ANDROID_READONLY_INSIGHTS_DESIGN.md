# Issue #79 — Android read-only financial insights

Status: **development-complete on isolated branches, tested with disposable data, UNRELEASED.**
Branches: Windows `opencode/windows-readonly-insights` (pushed, `7eb1b29`), Android
`opencode/android-readonly-insights`. Full evidence: `docs/ANDROID_READONLY_INSIGHTS_EVIDENCE.md`.

## Owner-approved scope

Four read-only views on the phone, derived only from Windows-authoritative facts:

1. **Mera Hisaab** — expenses, Cash/Bank and verified balances, review flags, period filter.
2. **Udhaar** — supplier bills, paid / unpaid / remaining, statuses from Windows payables.
3. **Party / Supplier Ledger** — transaction history with original dates and vouchers, search
   and type filter.
4. **Project Summary** — per-project expense totals, category breakdown and date filter.

Hard limits respected: no phone-side accounting engine, posting, settling, editing or deleting;
no second backend, unauthenticated HTTP or protocol-1 break; missing cash/bank, classification,
payment source and opening balances stay unknown / needs review; offline snapshot shows provenance
and `Last synced` and is labelled stale; disposable data only. PR #74 stays OPEN/UNRELEASED.

## Implemented design

- **Windows composer** `windows/insights_snapshot.py` calls only existing report modules
  (`easyaccounting`, `payables`, `accounting`, `cashbank`, `projectreport`). Views: `hisab`,
  `udhaar`, `parties`, `party_detail`, `projects`. Response envelope carries `format`, `view`,
  `generated_at`, `as_of`, `source` (version/server/epoch/protocol) and `data`.
- **Transport** `windows/sync.py:323` adds one route to the existing sealed, paired-device
  `/api/sync` channel with a 2.5 MB cap. `pull`, `hello`, `PROTOCOL=1`, AADs, pairing and REST
  local-only prefixes are unchanged. Old clients/servers ignore the new route.
- **Phone cache** `android/src/core/insights.js` caches each view in `meta`, marks
  `last_synced`/`stale`/`offline`/`too_old`, and never computes money. A failed refresh keeps the
  last verified figures and shows a warning. `unknown_route` from an old Windows PC is handled as
  a normal refresh error, not a crash.
- **UI** `android/src/main.js` adds four screens plus Home tiles, shared provenance shell,
  period filters, supplier search and voucher/type filters. No posting affordance is added;
  the global Add tab is disabled on these screens. Existing light/dark CSS is reused.
- **Refresh** a successful `syncNow()` refreshes all four base snapshots; party detail fetches
  once when opened and missing from cache.

## Audit findings (completed)

- Android 1.0.9 `main.js` dispatcher/Home `data-go` binding was extended without changing the
  entries, receipts, settings or sync screens. Local `rows`/`local` have no accounting fields.
- Windows `/api/sync` is the only phone-reachable authenticated transport; financial REST routes
  remain local-only. Existing report functions may perform their usual Windows-authoritative
  derived-journal maintenance; the phone sends no financial writes.
- Exact source/line references, tests and 18 working light/dark screenshots are listed in
  `docs/ANDROID_READONLY_INSIGHTS_EVIDENCE.md` and `docs/evidence/issue-79/`.

## Verification

Windows focused **4/4**, full Python **233 OK / 4 skipped**, Android integration **26/26** (including old-Windows `unknown_route` backward-compat),
headless-Edge UI **20/20**, `node --check` and `npm run bundle` OK. Compile verification:
`npm run sync` + unsigned `gradlew assembleDebug` **BUILD SUCCESSFUL** (JDK 21 / SDK 36,
SHA-256 `AF498AF7A7B7B117B88CE34AC83E3476CFE6D4CF4DCEFF0F1B51726A1CF46103`) — never installed,
signed or released.

## Still not done / genuine limits

No physical-device run for these new screens, no signed build (only an unsigned debug compile),
no production pairing/sync, no owner verification, no accountant review of real books, no release,
and PR #74 untouched. Tax and
multi-currency remain owner-deferred (`T-No`, `M-No`). Legacy V1 tests stay SKIPPED because the
original source is unavailable.

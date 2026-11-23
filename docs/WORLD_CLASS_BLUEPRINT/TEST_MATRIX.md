# Test evidence matrix
Every applied change must map to a relevant case and include command, fixture, output, exit, SHA and evidence link. Old logs cannot certify new changes.
| Risk | Required test |
|---|---|
| Financial original | Original ID/date/voucher, qty/rate, adjustments, full Excel layout and report period carry unchanged |
| Payables/PR74 | Unpaid original receipt, first payment, partial/full, replay, reverse/unlink, archived ZIP, backup/merge and audit |
| Journal/report | Independent sums, balance journal, TB/P&L/BS, proper unknown classification |
| Windows UI | Normal/long/empty/errors; simple entry, Save & New, keyboard, search, receipt viewer, reports and backup |
| Android UI | 4 read-only insights, offline stale, period filters, local entry, Back, camera/permission and update |
| Sync | Sealed authentication, old PC compatibility, 200+ ops, duplicate replay, stale epoch, interruption, hash integrity |
| Security | Unauthorized access denial, secret scan, update signature and package/certificate checks |
| Accessibility | Keyboard focus, labels/roles, contrast measurements, mobile touch and reduced motion |
| Visual | Light/dark at 360/392/412/480/768/1280/1440 and relevant physical DPI |
| Performance | Repeatable seeded large fixture and cold/warm p50/p95; compare baseline |
| Windows release | full tests, version bump, Sandbox previous→new, signed public verify, verified rollback |
| Android release | original cert/keystore, verified APK/ZIP, signed shared feed, in-place install preserves data |
| External | Owner-run full bidirectional sync, real-books independent accountant signoff (never self certify) |
Hard-stop: duplicate journal, lost original, fake payment, wrong SHA, broken restore, invalid signature, changed sensitive data, mandatory FAIL or permission missing. Keep authentic V1 tests SKIPPED until genuine original V1 source.

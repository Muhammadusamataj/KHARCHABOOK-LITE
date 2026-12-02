# KharchaBook Lite 2.8.1 → 2.8.2 patch (P1 maintenance)

Four review findings, no schema change (data format stays 13). Copy the files over your 2.8.1 source,
same paths. Then run `python tools/checks/check_all.py --full`.

## Files in this patch
- windows/app.py                          (VERSION 2.8.2 + dashboard read failure is logged)
- windows/CHANGELOG.md                    (2.8.2 entry, sequence 62)
- windows/packaging/version_info.txt      (2.8.2)
- windows/packaging/KharchaBook.nsi       (default VERSION 2.8.2)
- windows/packaging/check_build_version.py (now also refuses a stale CHANGELOG)
- windows/migrations/README.md            (new: the .sql files are notes, not migrations)
- windows/tests/test_version_consistency.py (new: 3 tests)
- windows/tests/e2e_daily_expense_windows.cjs
- windows/tests/e2e_quiet_precision_final_gates.cjs
- tools/checks/suites.json                (both skips removed — nothing is skipped any more)

## 1. Version drift is now a test
`check_build_version.py` already compared app.py ↔ version_info.txt ↔ NSIS, but only the build .bat
ran it. It now also requires the top CHANGELOG entry to match, and a new test runs the whole check
inside check_all.py / CI. A build with stale metadata is refused before packaging.

## 2. Dashboard no longer fails silently
`info()` (app.py:1034) swallowed every error while reading preferences and counts: the window got a
half-filled payload and nothing was written anywhere. It now writes `info: <error>` to kharchabook.log
like the rest of the app.

## 3. Signed-update browser gate is version-aware
The old fixture waited for a 2.6.8 offer and asserted the running app was 2.6.7. On 2.8.1 the app
correctly ignores 2.6.8, so the gate failed for the right reason and told us nothing.
Now the gate reads the running version, asks the published feed, and:
 - newer release offered → download it, verify size + SHA-256, open the install confirmation, Not Now
   must not install anything (the original safety assertions, unchanged);
 - nothing newer → the only correct answer is "KharchaBook is up to date", and any offer of an older
   release fails the gate.
So the update path stays covered between releases, and the "never offer an older build" rule is
covered always.

## 4. Daily-expense gate runs in the shared harness
It needed a hand-started server on port 19053 plus KB_FIXTURE_DATE. It now uses QP_URL from
tools/checks/check_all.py and defaults the date to the machine's own today; the disposable-server
guard is unchanged (QP_DISPOSABLE=1 or KB_DAILY_DISPOSABLE=1). Both skips are gone from suites.json.

## Verified here (Linux, no Windows UI)
- `python packaging/check_build_version.py` → "Build version consistent: 2.8.2"
- `python -m unittest test_version_consistency -v` → 3 tests OK
- `python -m py_compile app.py check_build_version.py test_version_consistency.py`
- `node --check` on both browser tests; suites.json parses; newerVersion() unit-sanity (2.8.1<2.8.2,
  2.6.8<2.8.1, 2.9.0>2.8.2, equal → false)

## Not verified here — please run on Windows
- `python tools/checks/check_all.py --full` (Edge + Playwright). The two re-enabled browser tests are
  the ones to watch; everything else in the patch is static metadata and one log line.

# KharchaBook Lite 2.2.0 — test results

Every result below comes from a test that was **actually run** on 10 Nov 2026. Raw logs are in `packaging/test-results/`.

**Environment**
- Ubuntu 24.04 with Wine 9, running the **real NSIS installers and the installed `KharchaBook.exe`**. The exe was built with PyInstaller on Windows CPython 3.12.
- Chromium through Playwright for the interface.
- Python 3.13 for the backend suite.
- **Not tested on a physical Windows 10/11 PC.** See "Not verified" at the end.

## Summary
| Suite | Result | Log |
|---|---|---|
| Backend unit + integration (`tests/test_backend.py`, `tests/test_v22.py`) | **42 / 42 passed** (v1 and 2.1 comparison tests enabled) | `backend_unittest_v22.log` |
| Windows (Wine): 2.1 → 2.2 upgrade, 2.2 features, signed update, failed update, rollback, uninstall | **58 / 58 passed** | `wine_v22_upgrade_update_rollback.log` |
| Windows (Wine): fresh 2.2 install over a v1 database, Excel format, restart, uninstall | **26 / 26 passed** | `wine_v22_fresh_install_v1_data.log` |
| UI: v2.2 features (`tests/e2e_v22.js`) | **8 / 8 passed** | `ui_v22_features.log` |
| UI: regression of all 2.1 flows (`tests/e2e_regression.js`) | **29 / 29 passed** | `ui_regression_v21_flows.log` |
| Accessibility: axe-core WCAG 2.1 A/AA, 11 screens × light/dark | **22 / 22 screens with 0 violations** | `axe_wcag21aa_v22.log` |
| Migration SQL docs produce the same schema as `store.migrate()` | identical (format 3) | run by hand, see below |

## Scenarios covered
**Upgrade and data safety**
- Upgrade from a real 2.1 database:
  - every entry and total kept;
  - format 3 with integrity "ok";
  - a 2.1 custom category ("Guard Salary") kept;
  - an old "Food" entry not reclassified;
  - safety copies made by both the installer and the app;
  - 2.1 kept for rollback.
- 2.1 still opens and writes a 2.2 database:
  - backend test with the 2.1 data layer;
  - the full 2.1 app server started on a 2.2 database (29 entries) and saved a new entry, outside Wine.
- A v1 database installed under 2.2: all 33 entries kept. Excel export matches the v1 output **cell by cell** (value, number format, font, column widths, freeze panes, orientation).
- Export headers checked exactly:
  - Plot: `Date | Voucher no. | Discription | Qty | Dr | Cr | Total Amount`
  - General: `DATE | DISCRIPTION | AMOUNT | TOTAL`
- Import never imports the running-total column (existing import tests).

**Categories**
- Default lists per register type; custom categories; duplicates refused ignoring case.
- Rename with or without updating past entries, plus undo.
- Turn off and on, reorder, and delete only when unused.
- Fixed mode blocks unknown categories from the PC and phone, but not from imports or restores.
- Sub-category and rate saved from quick entry in the UI (Material › Cement, 50 × 1,450 = 72,500).

**Backups**
- Two destinations both written.
- Drive copy encrypted: no readable database inside; a wrong password is refused and the right one opens it.
- Password stored with DPAPI, never in plain text in `settings.json` (checked in the installed exe).
- Drive folder removed:
  - the local backup still succeeds;
  - Drive is marked failed and set to retry;
  - **the folder is not re-created** (bug found by this test and fixed in 2.2.0).
- Drive folder back: caught up, failures reset.
- No overlapping jobs.
- Backup on exit only when the data changed.
- Drive status never claims an upload.

**Transfer**
- Per-conflict choices.
- Merging the same file again changes no totals.
- Categories and preferences travel; window, backup, phone and update settings don't.

**Persistence:** after a restart of the installed exe, these were all kept:
- entries;
- entry preferences and density;
- phone access (on);
- backup destinations and encryption;
- custom categories.

**Window:** placement logic. A saved off-screen position is recovered onto a display, maximized is the default, and sizes are clamped. These are unit tests of `window_args`, using a stubbed monitor list.

**Signed updates (installed exe, real release tool and the real 2.2 signing key)**
- Refused:
  - tampered manifest;
  - unsigned manifest;
  - manifest signed with a different key;
  - modified installer, refused at download with nothing staged;
  - replayed older manifest;
  - downgrade or re-offer of the installed version.
- Genuine 2.2.1:
  - offered with its notes, staged and verified, then installed;
  - **the app re-opened as 2.2.1 by itself**;
  - all entries kept, verified pre-update backup made;
  - "Updated" result shown;
  - 2.2.0 kept for rollback.
- Failed update: a signed test installer that exits with error 3 left the data intact (integrity ok), **2.2.1 re-opened** and the failure was reported.
- Offline or unreachable update source handled gracefully (backend test).
- Rollback 2.2.1 → 2.2.0: data readable and writable. Uninstall removes the program and keeps the data.

**Phone access**
- Session expiry after 30 days idle and 90 days maximum (backend).
- Phone access still on after a restart (Wine).
- Passcode and admin-action restrictions (2.1 tests, still passing).

**PDF**
- One-page summary is exactly 1 page with 23 entries and with 3,000 entries.
- Full statement with 3,000 entries: 138 pages in 6.5 s.
- Notes and header line.
- Summary PDF produced by the installed exe and downloaded from the UI.

## 2.2.1 update (Description wrapping) — tests run on 10 Nov 2026
| Suite | Result | Log |
|---|---|---|
| **Real update 2.2.0 → 2.2.1 through the UI.** The delivered 2.2.0 installer was installed under Wine. Playwright clicked Settings › Software Updates › **Check for Updates** › Download › **Install & Restart**, against the signed update folder (real release key). | **18 / 18 passed** | `wine_v221_update_from_220_via_ui.log`, `screens-v221/` |
| Fresh 2.2.1 install over a v1 database (Excel identical to v1, restart, uninstall keeps data) | **26 / 26 passed** | `wine_v221_fresh_install_v1_data.log` |
| Backend unit + integration | **42 / 42 passed** | `backend_unittest_v221.log` |
| UI regression of all 2.1 flows | **29 / 29 passed** | `ui_regression_v221.log` |
| UI v2.2 features | **8 / 8 passed** | `ui_v22_features_v221.log` |
| Description wrapping: no horizontal scroll at 1456 / 1100 px; row heights grow (97 / 59 / 39 px in the installed 2.2.1); inline editor auto-grows | passed | screenshots |

The update test checks that:
- 2.2.1 is offered with its notes, verified, installed, and **re-opens by itself**;
- the "KharchaBook updated to 2.2.1" message appears;
- 2.2.0 is kept for Go back, and a verified pre-update backup is made;
- entries, totals and the long description are unchanged, with integrity ok;
- theme and entry preferences, custom category and sub-category, backup folder, retention and schedule, phone access, and update source are kept;
- `settings.json` is carried over;
- Excel is identical before and after, and to v1;
- after the update, Check for Updates says "up to date", so there is no re-install loop.

Accessibility: same result as 2.2.0. One pre-existing finding remains: the amber "Not backed up yet" sidebar label (light theme) is below 4.5:1 contrast. It was left as is because that UI is unrelated to this fix.

## Commands
```
KB_V1_APP=<v1 app.py> KB_V21_DIR=<2.1 source> python -m unittest discover -s tests
node tests/e2e_v22.js http://localhost:8765        # needs sample data loaded
node tests/e2e_regression.js http://localhost:8765 <screenshot dir> <import.xlsx>   # empty data folder
bash packaging/test_installer_wine.sh dist/KharchaBook-Lite-Setup-2.2.0.exe <v1 app.py> <work>
bash packaging/test_v22_wine.sh Setup-2.1.0.exe Setup-2.2.0.exe Setup-2.2.1.exe failing-Setup-2.2.2.exe key.pem <v1 app.py> <work>
```

## Not verified (needs a real Windows PC)
See `KNOWN_LIMITATIONS.md`. In short:
- the Edge app window itself (maximized with the taskbar visible, restored position, DPI scaling across monitors, single-instance focus);
- real Google Drive upload;
- DPAPI on real Windows (Wine provides an implementation);
- SmartScreen behaviour;
- Windows Firewall prompts for phone access;
- **an update interrupted by a power cut or forced kill during file copy.** The installer's restore-previous path (`.onInstFailed` / copy failure) was not triggered in any test. Only the "installer fails cleanly" case was tested.

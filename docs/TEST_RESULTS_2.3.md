# KharchaBook Lite 2.3.0 — test results (bills & receipts)

Every result below comes from a test that was **actually run** on 10 Nov 2026. Raw logs and screenshots are in `packaging/test-results/` (`*_v230*`, `screens-v230/`).

**Environment**
- Ubuntu 24.04 with Wine 9, running the **real NSIS installers and the installed `KharchaBook.exe`** (PyInstaller, Windows CPython 3.12, Pillow 13 with WEBP).
- Chromium through Playwright, in desktop and mobile emulation.
- Python 3.13 for the backend suite.
- Not run on a physical Windows PC or a physical phone. See `KNOWN_LIMITATIONS.md`.

## Summary
| Suite | Result | Log |
|---|---|---|
| **Windows: 2.2.1 → 2.3.0 via signed update** (real UI: Check for Updates › Download › Install & Restart), attachments in the exe, phone upload over Wi-Fi, backups, transfer to a 2nd PC, merge twice, remove/recover, rollback to 2.2.1, reinstall | **37 / 37 passed** | `wine_v230_update_attachments_transfer_rollback.log` |
| Windows: fresh 2.3.0 over a v1 database (Excel identical to v1, restart, uninstall keeps data) | **26 / 26 passed** | `wine_v230_fresh_install_v1_data.log` |
| Backend unit + integration: 42 existing + 13 new attachment tests | **55 / 55 passed** | `backend_unittest_v230.log` |
| UI: attachments, desktop | **16 / 16 passed** | `ui_attachments_desktop_v230.log` |
| UI: attachments, phone (390 px, touch, mobile emulation) | **17 / 17 passed** | `ui_attachments_phone_v230.log` |
| UI: regression of all 2.1 flows | **29 / 29 passed** (see note) | `ui_regression_v230.log` |
| UI: v2.2 features | **8 / 8 passed** | `ui_v22_features_v230.log` |
| Accessibility (axe-core, WCAG 2.1 A/AA): 11 screens plus the expense sheet with receipts and the viewer, light and dark | **0 violations** | `axe_v230.log` |
| Migration SQL docs (0000 → 0002) produce the same schema as `store.migrate()` | identical (format 4) | run by hand |

**Note on the 2.1 regression suite:** the first run had one failure, "next voucher number suggested (V4)", a timing-dependent check (`ui_regression_v230_run1_flaky.log`). The next three runs all passed (29/29). Nothing in that flow changed in 2.3.

## Scenarios covered
| Scenario | Where | Result |
|---|---|---|
| Attach one photo | UI desktop + phone, exe | passed |
| Attach multiple photos to one entry | UI (3 at once), exe (2 per entry) | passed |
| Attach a PDF (and PNG, WEBP) | UI, exe | passed |
| Preview before upload; optional compression offered | UI desktop + phone | passed |
| Phone: **Take Photo** (`capture=environment`) + **Choose File** | UI phone | passed |
| Phone upload over Wi-Fi: refused when not signed in; signed in → uploaded and viewable; admin actions 403 | exe (LAN listener), backend | passed |
| View (viewer, "1 of 3", ←/→, original size, Esc), download original byte-for-byte | UI, exe | passed |
| Thumbnails generated inside the exe (Pillow, WEBP) | exe | passed |
| Paperclip + count in the register | UI, exe | passed |
| Remove with inline confirmation → Undo; Recently Deleted → restore | UI, exe, backend | passed |
| Replace (old one to Recently Deleted) | backend | passed |
| Deleting an entry keeps its receipts; restoring the entry brings them back | backend | passed |
| Restart: receipts remain | exe, backend | passed |
| Malicious / broken files refused (renamed .exe, HTML as PNG, PDF with JavaScript, truncated JPEG/PDF, empty, HEIC, >25 MB, wrong extension); path tricks | backend, exe | passed |
| Content-addressed storage; identical file stored once | backend, exe | passed |
| Purge after 30 days; unreferenced files cleaned | backend | passed |
| Local backup contains all receipt files; Drive copy encrypted (chunked) | exe, backend | passed |
| **Export and restore a backup to another PC** (replace) → receipts present, SHA-256 verified, bytes identical; recoverable removal travels too | exe, backend | passed |
| **Merge the same transfer twice** → no duplicate records or files; receipts added on the other PC come across; Undo of merge | exe, backend | passed |
| Encrypted backup/restore (wrong password refused; multi-chunk round trip; tamper and truncation detected) | exe, backend | passed |
| 2.2 plain and 2.2 encrypted backups still restore | backend | passed |
| Backup made by 2.2 after rollback (records without files) → restores safely on the same PC and on another PC | backend | passed |
| Missing / damaged receipt file → backup **refused** (never false success), Check Receipts finds it, record removal unblocks | backend | passed |
| Damaged receipt inside a backup / truncated backup / backup missing a receipt → refused on restore, nothing changed | backend | passed |
| **Excel export unchanged** (with receipts attached; before and after the update; vs v1) | backend, exe | passed |
| PDF statement unchanged by default; optional receipt marker | run by hand (rendered and checked) | passed |
| Migration v3 → v4 keeps every entry; snapshot taken | backend, exe | passed |
| Update 2.2.1 → 2.3.0: detected, verified, installed, re-opened, pre-update backup, all data, prefs, backup destinations and password intact | exe (real UI) | passed |
| After the update: Check for Updates says up to date | exe | passed |
| Go back to 2.2.1: opens 2.3 data, can save, receipt files untouched; reinstall 2.3.0 → receipts intact | exe | passed |

## Not verified
- The PDF *inline* preview in Edge (headless Chromium has no PDF viewer).
- A physical phone camera.
- A power cut in the middle of a backup or restore. Writes go to temporary files, are checked, then renamed; truncated files were tested.

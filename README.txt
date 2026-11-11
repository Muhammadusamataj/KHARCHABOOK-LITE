KHARCHABOOK LITE 2.5.2 — MAINTENANCE CANDIDATE SOURCE
Read AGENTS.md, docs/CURRENT_STATUS.md, docs/QUALITY_TRACKER.md and
docs/MASTER_QUALITY_HANDOFF.md for the Windows build and signed update evidence.

AI / CODING AGENTS: START WITH AGENTS.md and docs/CURRENT_STATUS.md; see docs/AI_PROJECT_CONTEXT.md for established requirements.

KHARCHABOOK LITE 2.5.2 — private, offline expense book for Windows
=================================================================

INSTALL / UPDATE
- For a fresh installation, run KharchaBook-Lite-Setup-2.5.2.exe. No administrator rights, Python or internet required.
- For a signed local update, verify your backup, extract the Signed Update Files ZIP and choose the inner KharchaBook Updates folder in Settings > Software Updates. Choose Check for Updates > Download > Install & Restart.
- Desktop shortcut + Start Menu entry "KharchaBook Lite". Uninstall from Settings › Apps.
- Updating from 2.0 / 2.1: just run the new installer. It closes the app, saves a safety copy
  of your data, keeps the old version so you can go back (Settings › Software Updates), and upgrades
  your data automatically. Nothing is deleted or rewritten.
- First run of a NEW installation starts empty (no demo transactions). Sample data is
  only added if you ask, and is marked "Sample" everywhere, including PDF statements.
- Windows SmartScreen may warn because the installer isn't code-signed:
  More info › Run anyway.

DATES: date fields follow Windows' "Short date" format. For DD/MM/YYYY: Windows Settings >
  Time & language > Language & region > Regional format > Change formats > Short date = dd/MM/yyyy.

WHAT'S NEW IN 2.4
- Select amounts or quantities (click, drag, Ctrl/Shift-click; long-press on a phone) for an
  instant Sum / Average / Min / Max bar. Nothing is changed.
- Search finds words, vouchers or an amount; "gera, gaira" finds either spelling. Count and
  total of matching entries shown separately from the selection.
- Export: when a search or date filter is on, choose "Filtered" or "Full register". The full
  register export is unchanged. Period exports start with a Brought forward balance.
- Summary by Category (read-only). Qty accepts a unit, e.g. "50 bags"; old entries untouched.

WHAT'S NEW IN 2.3
- Attach bills & receipts (photos or PDF) to any expense; Take Photo on your phone over Wi-Fi;
  full-screen viewer; receipts included in every backup and transfer file.

WHAT'S NEW IN 2.2  (full list: CHANGELOG.md)
- Remembers the window (opens maximized the first time), one copy at a time.
- Categories with sub-categories: Settings › Categories. Qty × Rate in quick entry.
- Backups to This computer AND Google Drive together, optional password.
- Signed software updates from a shared folder: Settings › Software Updates.
- One-page PDF summary. Excel export unchanged.
- Guides: docs\UPGRADE_GUIDE.md, docs\BACKUP_AND_RESTORE.md, docs\UPDATE_PUBLISHING.md,
  docs\TEST_RESULTS_2.2.md, docs\KNOWN_LIMITATIONS.md

YOUR DATA
- %USERPROFILE%\KharchaBookLite\kharchabook.sqlite3 (same place as v1/v2.0).
- Backups:        %USERPROFILE%\KharchaBookLite\Backups  (or a folder you choose)
- Safety copies:  %USERPROFILE%\KharchaBookLite\Backups\Safety  (made automatically before
                  every restore, merge, import, data upgrade and app update)
- Uninstall asks before deleting data (default: keep).

BACK UP, RESTORE, MOVE TO ANOTHER PC  (Settings › Backup & Transfer)
- Automatic backups: on by default, daily, only when something changed, plus when you
  close the app. Choose any folder — including Google Drive for Desktop (G:\My Drive),
  OneDrive or Dropbox; KharchaBook suggests them. Keeps the last 30 (adjustable).
- Back Up Now, and a status line in the sidebar ("Backed up 2 hours ago").
- Save Transfer File: one .kbackup file with all registers, entries, vouchers, history,
  theme and report branding. Copy it by USB / email / WhatsApp / Drive.
- On the other PC: install KharchaBook, choose "Restore or transfer" (or double-click
  the .kbackup file) and pick:
    Merge   — adds what's new; nothing is removed. Detects entries already present,
              possible duplicates (same date + description + amount), entries changed on
              both PCs (you choose which wins), and entries you deleted on this PC
              (they don't come back unless you ask).
    Replace — this PC becomes an exact copy of the backup (asks for confirmation).
  Either way a safety copy is saved first and the result screen offers Undo.
- Every backup is a verified snapshot (SQLite online-backup API, integrity-checked,
  SHA-256 fingerprinted, written to a temporary name then renamed). The live database
  is never copied or synced directly, so cloud sync can't corrupt it.
- Damaged/incomplete files are refused with a plain explanation; your data is untouched.
- If the database itself is ever damaged, KharchaBook opens in recovery mode and lists
  your backups to restore from (the damaged file is kept aside).

PHONES ON THE SAME WI-FI  (Settings › Phone Access) — optional, off by default
- Choose a passcode, turn it on, scan the QR code with the phone's camera.
- Phones sign in once (stays signed in); each phone can be signed out from Settings.
- Phones can add, edit and export entries. Backups, restore and settings stay on the PC.
- Use on a trusted home/office Wi-Fi only. Windows asks once to allow it: choose Allow.
- Note: traffic on the local network is plain HTTP (no certificate warnings on phones);
  the passcode keeps other devices out, but anyone who can capture your Wi-Fi traffic
  could see it. Do not enable on public/guest Wi-Fi. Never port-forward.

FAST ENTRY
- N new expense · V multi-line voucher · Q quick-entry row in a register
- Enter saves · Ctrl+Enter saves and starts the next one · / search · 1 2 3 switch views
- Descriptions autocomplete from your history and bring their category along; new
  descriptions get a suggested category (cement → Material, labour → Labour, ...).
- Amounts accept sums: 50*1350, 1,200+800.
- Double-click any cell to edit in place; Enter / Delete (with Undo) / D duplicate rows.
- Click a voucher chip to see that voucher's lines.

EXCEL IMPORT  (register ⋯ menu › Import from Excel, or Settings › Data & History)
- Your original sheets work as they are (Date, Voucher no., Discription, Qty, Dr, Cr...
  and DATE, DISCRIPTION, AMOUNT, TOTAL), as well as KharchaBook's own Excel files and CSV.
- Columns are detected automatically (changeable), dd/mm/yyyy dates, "Plot" opening row,
  Dr/Cr, blank dates carried down, totals rows skipped.
- Preview shows every row as New / Already in register / Problem. Duplicates are left
  unticked. One click to Undo the whole import.

EXCEL EXPORT — unchanged
- Exactly the original simple layout; the export code is byte-for-byte the v1 code and
  automated tests compare every cell, formula, format, font and width with the original.

PDF STATEMENTS
- Period selection, brought-forward, category summary (optional), voucher subtotals
  (optional), business name / logo / prepared-by / approved-by / footer note
  (Settings › Reports & Branding). On the PC, exports save straight to Downloads with
  "Show in Folder"; "Share PDF" uses the Windows share sheet where available.

HISTORY & RECOVERY
- Every add / edit / delete (and who did it: this PC, phone, import, restore) is kept.
- Recently Deleted brings back entries or whole registers with all their entries.
- Change History can revert edits and undo imports.

BUILD FROM SOURCE
- Windows: install Python 3.10+ and NSIS 3, run BUILD_INSTALLER_WINDOWS.bat.
- Linux (how this installer was built): bash packaging/build_installer_linux.sh
- Tests:   python -m unittest discover -s tests          (set KB_V1_APP=<v1 app.py> for
           migration/Excel-format tests)
           bash packaging/test_upgrade_wine.sh <2.0.0 setup> <2.1.0 setup> <v1 app.py> <dir>
           bash packaging/test_installer_wine.sh <setup> <v1 app.py> <dir>

PROJECT LAYOUT
  app.py          HTTP server, security gate, desktop window, updates/rollback
  store.py        database: migrations, history, recovery, validation
  backup.py       backups, transfer, merge/replace, scheduled backups
  importer.py     Excel/CSV import + duplicate detection
  lan.py          phone access (passcode, sessions, lockout)
  ledger_excel.py original Excel export (verbatim, do not change)
  report_pdf.py   PDF statements
  static/         interface (index.html, app.css, app.js, features.js, login.html)
  packaging/      PyInstaller spec, NSIS script, build + Wine test scripts, preview
  tests/          automated backend tests

LICENSES: Inter (SIL OFL 1.1), openpyxl (MIT), ReportLab (BSD), Pillow (MIT-CMU),
segno (BSD), PyInstaller bootloader (GPL + exception), NSIS (zlib).

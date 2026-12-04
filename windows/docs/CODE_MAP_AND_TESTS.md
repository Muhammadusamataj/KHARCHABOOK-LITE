# Master quality candidate — 2.5.0 (unreleased)

The older v2.4 map below remains historical context. Current additions:

| Files | Responsibility |
|---|---|
| `importer.py`, import routes in `app.py` | Worksheets/date choice, conservative multiset matching, reviewed classifications, atomic durable replay protection. |
| `store.py`, `static/analysis.js` | Scoped exact bulk-deletion preview/confirmation and whole-batch History Undo; calculation selection itself stays read-only. |
| `bill_book.py` | Existing voucher-indexed A4 receipt PDF renderer; explicit repeated references, missing warnings, absolute page ranges; supporting section extension. |
| `project_file.py`, `static/project_file.js`, `migrations/0003_v4_to_v5.sql` | Lightweight supporting metadata/reused immutable originals, metadata search, optional expense links and composed final handover. |
| `tests/test_import_integrity.py`, `test_financial_audit.py`, `test_bulk_delete.py`, `test_bill_book.py`, `test_project_file.py` | Financial/security/receipt/document/data-preservation regressions on disposable data. |
| `tests/e2e_quality.py`, `e2e_numeric_integrity.py`, `e2e_bill_book.py`, `e2e_project_file.py` | Chromium desktop/mobile acceptance; installed executable `/usr/bin/chromium`. |
| `packaging/check_build_version.py`, `requirements-tested.txt` | Candidate build metadata consistency and tested dependency versions; no signing. |

Run `python -m unittest discover -s tests -v` after installing the runtime dependencies and the test-only `PyMuPDF==1.26.5` used for PDF rendering and text extraction. Five tests need genuine original fixtures. Browser tests use Playwright and a Chromium browser. Older JS suites accept `KB_CHROMIUM` for the installed browser. See `QUALITY_TRACKER.md` for Windows verification and `packaging/test-results/quality/phase6-*` for historical evidence. Read `MASTER_QUALITY_HANDOFF.md` before integration or packaging.

---

# Current code map and test entry points — v2.4.0

## Core modules (verify against source when modifying)

| Path | Responsibility / entry point |
|---|---|
| `app.py` | App version/config, HTTP request handler (`Handler`), API/export routing, Windows app lifecycle, backup/update integrations. |
| `store.py` | SQLite schema and migrations, validation (`clean_expense`), `clean_unit`, `search_matcher`, transactional CRUD, history, categorization. `SCHEMA_VERSION=4`. |
| `backup.py` | `.kbackup` creation/validation, encryption, merge/replace, destination scheduling, restore and receipt inclusion. |
| `attachments.py` | Receipt content validation, immutable/hash-based storage, expense linkage, thumbnails, cleanup and checks. |
| `lan.py` | Phone-access passcode, sessions, lockouts. |
| `importer.py` | Excel/CSV detection, date/amount parsing, duplicate-aware preview/import. |
| `ledger_excel.py` | **Legacy full-register Excel generator** `sheet_bytes` — protected compatibility area; separate `filtered_sheet_bytes` for v2.4 period/search exports. |
| `report_pdf.py` | Branded PDF reports, periods, brought-forward totals. |
| `updates.py` | Signed update manifest verification/provider selection/staging/update scripts. |
| `ai_models.py`, `ai_chat.py`, `ai_server.py` | AI guide: model manager (one folder, pinned downloads, speed test), one-answer Ask guide with figure/script/loop guards, and the owner's own AI server (Ollama over Tailscale; private addresses only, no proxy/redirects). On the server: routine questions (`chat`), spending questions explained from Ask's figures (`explain`), the guide it reads (`static/ai/kharchabook-guide.md`, `Knowledge`) with the owner's `AI notes.txt`, and Right/Wrong ratings with corrections (`Feedback`, `ai-feedback.jsonl`). Tests: `test_ai_models.py`, `test_ai_chat.py`, `test_ai_server.py`, `test_ai_routine.py`, `e2e_ai_*.cjs`. |
| `static/index.html`, `static/app.css` | Frontend markup/styles and responsive layout. |
| `static/app.js` | Main register UI, search/filter, footer, expense editing and shortcuts, exports and routing. |
| `static/analysis.js` | v2.4 register numeric selection/summary/copy logic; read-only. |
| `static/features.js` | Auxiliary UI including vouchers, settings/features. |
| `static/attach.js` | Receipt interactions and mobile file capture. |
| `packaging/KharchaBook.spec`, `packaging/KharchaBook.nsi` | Windows packaging, setup and update installer behavior. |
| `packaging/release_tool.py` | Sign/publish/verify stable/beta update manifests; signing key is external. |
| `tests/` | Backend and browser suites; start with `test_v24.py`/`e2e_v24.js` for new analysis behavior. |

## Build/test navigation (do not improvise CLI arguments)
- Install Python dependencies as appropriate using `requirements.txt`; build requirements in `packaging/requirements-build.txt`. **Read those files and scripts before running installs/builds.**
- Backend: `python -m unittest discover -s tests` from repository root. Some older compatibility tests may need original v1 code passed via `KB_V1_APP`; report any skips/failures accurately.
- v2.4 focused backend: `python -m unittest discover -s tests -p 'test_v24.py' -v`.
- Browser tests are JavaScript scripts in `tests/e2e_*.js`; consult those files for server, Playwright, fixture and environment setup instead of assuming `npm test` exists.
- Linux Wine installer/update scripts are in `packaging/test_v24_wine.sh` and `packaging/test_update_ui_wine.sh`; follow documented argument conventions and required baseline installer assets.
- Windows build entry: `BUILD_INSTALLER_WINDOWS.bat`; Linux build entry: `packaging/build_installer_linux.sh`. Do not publish while building/testing on an unknown machine.
- Logs already in `packaging/test-results/` are historical artifacts and **not proof the current changes passed**. Generate new logs after any code change.

## Release source-of-truth warning
`docs/UPDATE_PUBLISHING.md` currently contains **older 2.2.1 example commands**, and `docs/KNOWN_LIMITATIONS.md` is headed **2.3.0**. Treat them as valuable historical guides, **not up-to-date release versions**. Check `app.py`, `CHANGELOG.md`, current code, `packaging/release_tool.py --help`, the signed manifest (if present), and `docs/RELEASE_CONTRACT.md` before preparing a new release.

## Physical environment gaps
The packaged tests include Wine + Chromium simulations. Real Windows Edge/WebView window placement, display scaling, clipboard interaction with actual Excel, and physical phone gestures/camera should be checked on owner's real devices. Google Drive for Desktop upload completion is a separate observation from successfully writing to the configured folder.

## Android companion sync (2.6.0 candidate)

- `sync.py` — `Engine.handle()` is the only entry point (`POST /api/sync`). Pairing (`pair_start`, `_pair`), sealed routes (`hello`, `pull`, `push`, `blob`, `apk_manifest`, `apk_chunk`), voucher reservation (`reserve`, `skip_reserved`, `release_device`), register snapshots (`ledger_rows`, `ledger_hash`). Read its module docstring before changing anything.
- `app.py` hooks: `SYNC` engine, `/api/sync`, `/api/lan/sync/pair|cancel|revoke` (local only), `meta()` voucher suggestion, `SYNC.bump_epoch` after Replace restore.
- `tests/test_sync.py` — a simulated phone (`Phone` class) speaking the real wire protocol.
- The Android app and its Windows-run integration tests live in the separate Android source.

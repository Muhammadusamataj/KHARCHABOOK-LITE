# Print Bills — isolated implementation handoff

Project: KharchaBook Lite. Source version 2.4.0; schema 4; no version bump, migration, installer or signed update. Branch: `feature/print-bills`. Baseline archive identifies source commit `a4039d5c10f70c1b83b3f1437eb7bf1ef9506b4b`; the ZIP has no Git history/remotes. A local baseline commit includes the supplied AI handoff.

## Approved scope and integration gate

Implements KB-006 and its optional KB-004 combined PDF only. The owner explicitly authorized isolated implementation while Excel/date work proceeds separately. Both supplied quality trackers are preserved alongside this note. They describe KB-001/002 defects; they contain no fixed source. **Integration with the latest fixed source and its import/date regression gate remains pending.** Do not copy this entire tree over parallel work. Apply/review this branch's diff and resolve shared `app.py`/`static/app.js`/`static/analysis.js` edits deliberately.

Project File (KB-008) remains planned. No independent documents, document links, schemas or retention semantics were added. The standalone `bill_book.build()` takes selected entry/attachment metadata and optional report bytes; future supporting-document work can reuse the PDF composition without changing original receipts. No Android, sync or Tailscale work.

## Existing systems inspected and reused

- `attachments.py`: immutable content-addressed files, original names, reference rows, file integrity hashes, attachment listing and lock. No changes to this module.
- `app.py::build_receipts`: existing register/date/IDs selection and ZIP workflow. ZIP implementation unchanged, including its historical missing-file behavior; new PDF export never copies that silent skip.
- `ledger_excel.py::rows`: existing chronological ledger rows; original full/filtered Excel generators unchanged.
- `report_pdf.py::build`: existing summary and statement, opening, brought-forward, expenses/adjustments and closing balances. Generator unchanged; combined output calls it for summary and full statement from the same ledger snapshot.
- Existing Reports screen, native Downloads save endpoint, inline PDF iframe, Open & Print, and register numeric selection bar.

## Changes and use

- `bill_book.py`: natural voucher order, stable chronological ties, per-reference index and absolute PDF page ranges, A4 image/PDF appendix. Separate spellings/case/leading zeros stay distinct; no vouchers renumbered. Missing vouchers sort last. Originals stay untouched. No content deduplication: every reference prints, with repeated-content counts/labels. Amounts identify transactions and repeat per attachment; never sum the index as expenses.
- `app.py`: `book=bills` or `book=combined` on existing PDF export/save path. Full register/date range; explicit IDs supported for bills. IDs outside the chosen register rejected. Combined selection by arbitrary IDs is deliberately rejected because the existing report has full/period ledger semantics. Search API uses existing matcher. Selection metadata/branding read in one SQLite snapshot.
- `static/app.js`: Reports > PDF output > Print Bills / Project Report + Bills. Choose register and existing period controls; Download or Open & Print. Register menu shortcut opens the same screen. Inapplicable report options hidden for bills.
- `static/analysis.js`: Print Bills opens a printable PDF for the currently selected transaction IDs. No selection mutation or accounting changes.
- `requirements.txt`, packaging spec: `pypdf>=6.10,<7` and hidden import for the PDF composition module. Existing ReportLab/Pillow retained. No build/signing changes.
- Tests: `tests/test_bill_book.py`, `tests/e2e_bill_book.py`.

The new output is host-desktop only, per tracker. Existing phone receipt/report behavior remains available. Narrow-layout host browser was tested; this is not evidence of phone hardware behavior.

## Inclusion, failures and practical limits

Each ordinary image produces one full A4 page, with EXIF orientation, transparency on white and proportional fit. Very long images use full-width overlapping continuation pages so text is not shrunk to a narrow unreadable strip. Every pixel row remains included; originals are unchanged. No arbitrary landscape rotation. PDF page sequence, rotation and vector content are retained within A4 margins. Source PDF media boxes are used so a viewer crop cannot hide bill content. Header/footer stay outside the receipt body.

Missing, integrity-mismatched, corrupt, empty/encrypted or otherwise unreadable files produce one clearly indexed warning page per failed reference. PDFs with visible annotations/form fields require a flattened copy: unsupported content is warned about explicitly instead of losing invoice notes/field values. Links are removed from printable page copies. No receipts produces an explicit index-only PDF, including counts of entries with no attachments.

Export stops with a clear whole-export error beyond 1000 attachment references, 256 MiB of referenced source bytes or 3000 receipt pages. Repeated references count toward limits. A 120-second processing budget is checked between references; this is not a hard process timeout for a single parser operation. These limits reduce resource use; they are not a formal bound on parser memory. Choose smaller dates/selections for larger books. No silent partial PDF on limits. Actual physical printing and real-world faint/very long thermal invoice legibility still need owner review; unreadable source pixels cannot be recovered by export.

## Verification evidence

See current session results in `packaging/test-results/print-bills/` and the chat handoff. Tests use disposable SQLite databases and generated local images/PDFs, not private owner records.

Acceptance covers JPG/PNG/WEBP, multiple attachments, shared/blank/leading-zero vouchers, repeated content, rotated multipage PDFs, source corner text remaining inside A4 body (independent PyMuPDF renderer), missing/corrupt/encrypted/annotated receipts, empty selections, date scopes, separate Plot/General registers, combined totals, a long multipage index and 1000 references. Whole database SQL dumps (including history) and original file hashes are compared before/after export. Original ZIP content and original Excel/PDF regression tests remain covered.

Browser automation checks report output controls, preview URL, dates, native Downloads save, Open & Print, selected IDs, register menu/ZIP coexistence, narrow/desktop layout and JavaScript errors. Independent PDF rendering is inspected visually; browser-native PDF rendering is environment-dependent. No physical Windows/phone/printer, Wine installer/signing or latest-fixed-source integration test is claimed.

## Next action

Obtain the latest KB-001/002 fixed source, review/apply this branch's focused diff, rerun the combined regression suite and check real invoices on Windows/printer. Preserve the existing release version until integration is approved. The owner's mandatory release coordination is recorded: deliver exactly the Windows installer EXE, complete Source ZIP and compatible Signed Update Files ZIP only after integration approval. Use the existing `packaging/release_tool.py` staging/signing/verification workflow; preserve `updates.py` trusted public keys, folder/HTTPS providers, replay protection, installer hashes and schema checks. Increment the integrated application's version and signed manifest sequence from the then-current stable state. Verify signature, SHA-256, size and version consistency before testing Settings → Software Updates → Check → Install → restart with preserved entries, vouchers, receipts, settings and backups. Keep the published stable source untouched until all gates pass. No signing key or authorized release environment was supplied; do not fabricate a ZIP, create a replacement key, weaken verification or build a release from this outdated baseline. Actual signed update/restart testing is pending, not claimed by backend signature unit tests. No signed release has been published.

## Print Bills session verification — 11 Nov 2026 (unreleased)

- Baseline: `python -m unittest discover -s tests` — 65 tests, 58 passed, 2 failed, 5 skipped. The two existing LAN sign-in failures returned HTTP 503 instead of 401. No test expectations or network settings were changed to hide them.
- Final source: `python -m unittest discover -s tests -v` — 77 tests in 72.009 seconds: 70 passed, the same 2 failed, 5 skipped (legacy v1/v2.1 source fixtures absent).
- Focused: `python -m unittest discover -s tests -p test_bill_book.py -v` — all 12 passed. Includes whole-database dump/original-file hash comparisons and long image pixel-row coverage.
- Stress: 1000 included references, all duplicates retained, 1051 output pages / 51 index pages / 33,192,369 bytes; export plus verification about 19.8 seconds. No records or attachment bytes changed.
- Browser: `python tests/e2e_bill_book.py` — passed Chromium workflow, native save, preview URL, Open & Print, date selection, combined output, selection/menu and responsive checks, zero page errors. The combined preview was also visually inspected in Chromium; index and rotated PDF pages were rendered independently with PyMuPDF.
- Python compilation, JavaScript syntax and `git diff --check` passed. Unchanged baseline files verified by Git: importer, original Excel generator, receipt storage, report engine, backup, updater/trusted keys and release signing tool.
- Evidence: `packaging/test-results/print-bills/`. Physical Windows/phone/printer and real signed installer upgrade/restart were not run. Latest approved integrated source, private signing capability and authorized release environment remain unavailable. No release artifacts or publication.

## Follow-up verification — 11 Nov 2026

Print Bills implementation `be1f780a529c48d866fb6f0b96260e010b97d128` is preserved on `feature/print-bills`. This follow-up changes documentation/evidence only; no product code, test assertions, network settings, accounting semantics or version/sequence changed. No feature-caused regression was found, so no product fix was applied.

**Exact local base:** `8780e1d829c33b9510b5d5aa28468d51369abfdb` (supplied source plus AI handoff). The uploaded source ZIP advertises `a4039d5c10f70c1b83b3f1437eb7bf1ef9506b4b`; that upstream Git object/history was not supplied. Do not assume the local base is the latest approved Excel/date-fixed branch.

### Failures, reasons and severity

Both tests were rerun unchanged on the feature commit and on a clean detached worktree at the exact local base. Both failed identically on both commits, before any Print Bills path is exercised:

| Fully qualified test | Observed failure | Severity |
|---|---|---|
| `test_backend.T.test_lan_requires_passcode_and_protects_admin_actions` | First unauthenticated phone `GET /api/summary`: 503 instead of 401 (line 189). | P1 release-verification blocker: phone authentication/admin protection not fully verified in this environment. No confirmed authentication bypass. |
| `test_v23.V23.test_phone_can_upload_and_view_but_not_admin` | First unauthenticated phone attachment `POST`: 503 instead of 401 (line 257). | P1 release-verification blocker: phone attachment authorization not fully verified here. No confirmed data corruption. |

A separate observation-only rerun on the base captured the response body: `upstream connect error or disconnect/reset before headers. reset reason: connection termination` (`text/plain`). This points to the test environment's upstream transport path rather than the application's expected JSON 401. No proxy settings or assertions were changed. The exact infrastructure root cause remains unresolved; tests are not relabeled as passed or suppressed.

### Skips, reasons and severity

All five also reproduce on the clean base and feature commit:

| Fully qualified test | Missing fixture / skip reason | Severity |
|---|---|---|
| `test_backend.T.test_excel_export_identical_to_v1` | `KB_V1_APP` not supplied (`set KB_V1_APP`). | P1 legacy-format release validation gap; no observed format regression. |
| `test_backend.T.test_migrate_v1_database_preserves_everything` | Original app path `KB_V1_APP` missing (`set KB_V1_APP to the original app.py`). | P1 legacy data-preservation validation gap. |
| `test_backend.T.test_restore_raw_v1_database_file` | `KB_V1_APP` missing. | P1 legacy restore validation gap. |
| `test_backend.T.test_untouched_legacy_seed_is_flagged_not_deleted` | `KB_V1_APP` missing. | P1 legacy migration/seed-retention validation gap. |
| `test_v22.V22.test_upgrade_from_v21_database` | Original v2.1 source directory `KB_V21_DIR` missing (`set KB_V21_DIR`). | P1 v2.1 upgrade validation gap. |

These are missing-fixture skips, not passing compatibility checks. Existing source-based KB-001 import duplication and KB-002 date-integrity defects remain P0 in the quality-audit work; neither is fixed, overwritten or downgraded here. No new financial/data-integrity failure was found by this verification.

### Fresh verification results

- Exact failing-test rerun on base: 2 tests, both fail with the same 503/401 assertions. Base worktree remained clean.
- Exact seven-case rerun on preserved feature: 2 identical failures, 5 identical skips. Base-only skip rerun: 5 identical skips.
- Fresh focused acceptance suite: 12/12 pass in 28.842 seconds; 1000 references produce 1051 pages including 51 index pages, 33,192,369 bytes, export plus verification 19.61 seconds. The prior complete-suite result remains 70 passed, 2 failed, 5 skipped of 77; this follow-up adds no application/test changes requiring another complete run.
- Fresh synthetic visual fixture: examined the full 13-page combined contact sheet and individual index, invoice, EXIF image, warning, and financial pages; also compared separately rendered rotated original/output PDF pages. Portrait/landscape proportions, original PDF rotation, upright EXIF photo, invoice border/details, duplicate/shared references, blank voucher and explicit missing/corrupt warnings checked. No physical printer/Windows/phone test is claimed.
- Combined fixture index is page 4: V2 multipage original is pages 5–6; its missing second attachment page 7; V2 duplicate image page 8; V3 oriented image page 9; V4 missing page 10; V5 corrupt page 11; V10 duplicate page 12; no-voucher image page 13. V6/V7 entries have no attachments and no fictitious receipt page. Natural voucher grouping is separate from chronological financial-statement order.
- Counts reconcile: 5 included references, 2 missing references to one shared missing PNG, 1 corrupt PDF reference, 2 entries without attachments. No missing reference is silently deduplicated or omitted. Bills-only version has the same references at the corresponding pages starting with index page 1.
- Combined financial prefix page text exactly equals freshly generated existing standalone summary + full statement. Independent fixture arithmetic: opening 10,000 + expenses 10,000 − adjustment 200 = closing 19,800. Receipt counts do not determine any total.
- Whole SQL dumps (all tables including transactions/vouchers/history) and SHA-256 of every existing original stored attachment match before/after full, selected-entry, ranged, combined and ZIP exports. The fixture starts with deliberately missing/damaged files; export neither repairs nor deletes them.
- Evidence and before/after hashes: `packaging/test-results/print-bills/verification.log`. Rendered PDFs/images stayed in disposable `/tmp` test folders, not release artifacts.

### Integration/release status

KB-006 Printable Bill Book: **implemented and tested on isolated branch, integration pending, unreleased**. KB-004 summary + statement + bill appendix composition is implemented; broader future handover work is not claimed complete. KB-008 Project File: **pending, not implemented**. Preserve existing receipts, schema, backup/restore, original report engine, import/date work, trusted updater key and local-folder/HTTPS paths.

Wait for the latest approved Excel/import/date fixes before integration. Then run complete combined regressions, resolve the two LAN verification blockers and missing legacy fixtures, build/version/sign through the existing workflow, verify signature/hash/version/sequence and test Settings → Software Updates → Check for Updates → Install → restart with data/settings/backups preserved. Only the approved integrated release gets the mandatory three artifacts: installer EXE, complete Source ZIP, Signed Update Files ZIP. No release/merge/publication performed here.

### Exact changed-file manifest (base to verified branch)

```text
AGENTS.md
CHANGELOG.md
app.py
bill_book.py
docs/CURRENT_STATUS.md
docs/PRINT_BILLS_HANDOFF.md
docs/QUALITY_TRACKER_2026-11-11.md
docs/QUALITY_TRACKER_PROJECT_FILE_2026-11-11.md
packaging/KharchaBook.spec
packaging/test-results/print-bills/backend.log
packaging/test-results/print-bills/baseline.log
packaging/test-results/print-bills/bill-book.log
packaging/test-results/print-bills/browser.log
packaging/test-results/print-bills/verification.log
requirements.txt
static/analysis.js
static/app.js
tests/e2e_bill_book.py
tests/test_bill_book.py
```

## Owner acceptance and implementation freeze — 11 Nov 2026

**KB-006 Printable Bill Book: feature-complete and provisionally verified; NOT release-approved.** Freeze application implementation at `be1f780a529c48d866fb6f0b96260e010b97d128` on `feature/print-bills`. Documentation/evidence follow-ups do not authorize feature changes. Do not add features, merge, publish, bump release versions/sequences or build an independent release from this branch.

### Explicitly open blockers

1. **OPEN — P1 LAN authentication verification:** two tests return HTTP 503 rather than expected 401 on both local base and feature. Authentication protection remains unverified. Investigate local test-server/transport setup and obtain valid end-to-end authentication/authorization results before release. Do not weaken security, suppress tests or change expected assertions just to pass.
2. **OPEN — five legacy compatibility tests:** required original application fixtures are unavailable. These tests remain unverified, not passed. Obtain the original `KB_V1_APP` and `KB_V21_DIR` fixtures and run the named tests documented in the handoff.
3. **OPEN — source lineage/integration:** local Git base `8780e1d829c33b9510b5d5aa28468d51369abfdb` and archive-advertised upstream identity `a4039d5c10f70c1b83b3f1437eb7bf1ef9506b4b` differ. Verify lineage and reconcile the exact changed-file manifest against the latest approved source before integration. Never blindly overwrite newer approved changes.
4. **OPEN — real-device/release validation:** real Windows installation, phone testing, physical printing and actual signed updater installation/restart remain pending. Test Settings → Software Updates → Check for Updates → Install → restart and preservation of transactions, vouchers, receipts, settings and backups. Backend signature tests do not replace this check.
5. **OPEN — integrated release gate:** KB-001 Excel duplicate detection and KB-002 date integrity are the next P0 development priority. Integrate their latest approved fixes with the frozen Print Bills changes, then pass complete combined regression and signed-update tests. Signing capability/authorized release environment must be available; preserve trusted keys and existing verification and folder/URL update paths.

**Separate pending requirements:** KB-008 Project File, KB-003 Bulk Delete and KB-007 Android APK. No implementation of these is authorized by this freeze. No additional feature development on `feature/print-bills`.

Only the eventual approved integrated release receives exactly three deliverables: **Windows Installer EXE**, **Complete Source ZIP**, **Signed Update Files ZIP**. No release approval, merge or publication is implied by provisional feature acceptance.

## Master-cycle integration

The latest owner instruction authorizes integration on separate quality/master after P0 fixes/security/bulk-delete gates. The frozen feature branch is preserved. See QUALITY_TRACKER.md for the current authoritative scope and 100-test integration gate; historical freeze/release notes above do not stop the newly approved Project File phase. No release approval or publication.

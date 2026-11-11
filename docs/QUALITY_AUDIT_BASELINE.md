# KharchaBook Lite v2.4.0 — Verified Quality Issue Tracker

**Date:** 11 November 2026  
**Basis:** Actual uploaded `KharchaBook_Lite_v2.4.0_Source.zip` (read-only review) and user-reported real-world workflows.  
**Status:** Original source audit retained below, with a verified Print Bills implementation follow-up. KB-006 is implemented/tested on isolated `feature/print-bills` (`be1f780`); integration pending, unreleased. No installer build, signed update or publication. See `PRINT_BILLS_HANDOFF.md` for test/baseline evidence.

## User-raised matters (do not lose these)

| ID | Matter | Type | Status | Priority |
|---|---|---|---|---|
| KB-001 | Re-importing own exported Excel creates duplicate transactions when descriptions differ | Confirmed import matching weakness; exact user's rows not provided | P0 |
| KB-002 | Recently added Excel entries imported with September dates although November was intended | Ambiguous-date behavior confirmed; exact workbook root cause not yet proven | P0 |
| KB-003 | Select several wrong entries and delete them together, rather than deleting one by one | Genuine missing workflow | P1 after P0 |
| KB-004 | One-click neat, understandable final project handover/financial report | Existing summary + statement + bill appendix composition implemented/tested; broader handover scope pending | P1/P2 |
| KB-005 | Register organized by date and paper bills by Voucher No. | Already supported baseline; preserve, not a defect | No rewrite |
| KB-006 | Print all attached bill photos/PDFs as one organized, print-ready PDF, optionally appended to project handover report | Implemented and tested on isolated branch; integration pending, unreleased | P1 after import safety |
| KB-007 | Installable independent Android APK with offline entry and safe sync | Feasibility/project phase; NOT in current quality maintenance release | Deferred |
| KB-008 | **Project File**: voucher-wise digital archive for expense-linked bills, plus independent project supporting documents, with search, backup and optional one-click print/handover | New user-confirmed requirement; design/implementation pending | P1 after import safety |

**Deferred by the user:** Tailscale remote access and Android APK/offline two-way sync. Codex may audit feasibility separately, but **do not implement these in the current quality maintenance release**.

## Source-backed findings and safeguards

### KB-001 — Excel duplicate import
- `importer.py::mark_duplicates()` uses `(date, normalized_description, amount, direction)` and counts occurrences; it does **not** use voucher number.
- `app.py::parse_import()` fetches only date, description, amount, direction for matching.
- `static/features.js::importStep2.refresh()` preselects every row classified `new`; `app.py::import_apply()` accepts selected non-error rows.
- Reproduction on an isolated source-function call: an existing record with matching date/voucher/amount but slightly different description is classified `new`. Conversely, an equal date/description/amount but different voucher is classified `duplicate`.
- **Required fix:** distinguish `Already Exists`, `Possible Duplicate — review`, `New`, and `Invalid`, using conservative voucher-aware and quantity-aware evidence, count-aware matching, and revalidation at commit time. Preserve legitimate multi-line vouchers and truly repeated payments; do not overwrite or silently discard data. An unchanged KharchaBook export re-import should add zero records. Differing descriptions of plausible same transaction must not silently default to import.
- **Important:** Stable IDs can be used for future exports only if original workbook format stays exactly unchanged; do not sneak extra columns into the original export. A separate metadata-aware round-trip format is optional and must not replace the original format.

### KB-002 — Dates and import validation
- `importer.py::parse_date()` interprets text `11/09/2026` as **11 September 2026** and warns `Day/month assumed (dd/mm)`. For US style, `11/09/2026` might mean **9 November 2026**.
- `importer.py::parse()` fills a blank date from the previous row and marks a warning, but does not create an error.
- `importer.py::parse()` uses Cr if both Dr and Cr have values, rather than rejecting contradictory values.
- `importer.py::read_table()` reads only the first worksheet, which can be wrong for some workbooks.
- `static/features.js::importStep2.refresh()` preselects `new` rows even if they have warnings.
- **Required fix:** preview raw imported date alongside normalized interpretation; date-format selection/confirmation per file and unambiguous typing; block or require explicit review for ambiguous/missing/conflicting dates, and conflicting Dr/Cr. Never automatically substitute import date for transaction date. Distinguish genuine Excel date cells from text values. Confirm source workbook's stored date before blaming the import parser for user-specific rows. Offer worksheet selection if multiple sheets are present and relevant.
- **Testing:** DD/MM and MM/DD ambiguity (e.g. 11/09/2026), both day>12 and month>12, ISO, true Excel cells/serials, 1900 and 1904 workbook epochs, mixed years/months, blank dates, invalid dates, merged date cells, CSV, both Dr+Cr, negative amounts, thousands separators, formulas, double-import. Preserve existing original formats.

### KB-003 — Safe selected-entry bulk delete
- `static/analysis.js` maintains selected transaction IDs for **read-only calculations**, but has no bulk-delete UI action.
- `store.py::delete_expense()` supports one-at-a-time deletion with history; `store.py::undo_batch()` reverses new-created records but is **not** a ready-made multi-delete restore mechanism.
- **Required UX:** explicit `Delete Selected` action only after selection (desktop/phone where authorized), show register, exact count, vouchers/preview, amount/net effect, and a conspicuous confirmation. Never trigger deletion through an ordinary Delete keyboard shortcut or cell drag.
- **Required backend:** one atomic operation, max selection size/reasonable limits, scope/authorization checks, pre-operation safety snapshot, same batch ID for audited deletions, one-click `Undo Bulk Delete` restoring all entries and their receipts. History and Recently Deleted must remain consistent. Clear selection after completion.
- **Import-specific:** keep `Undo Import` as the preferred one-click remedy for a bad complete import; do not substitute mass delete for import correctness.

### KB-004 — One-click Project Handover Report (not a replacement engine)
- Existing UI (`static/app.js::viewReport`) already supports `Full statement`, `One-page summary`, category summary, optional voucher subtotals, receipt markers, prepared/approved branding and notes.
- Existing PDF implementation `report_pdf.py::build()` already includes category totals, monthly figures, largest expenses, detailed transactions and running balances, and optional voucher subtotals.
- **User need beyond current UI:** one clean, shareable **single PDF** with an executive cover/summary followed by an auditable project-level detail annex. Should explain project financials to a homeowner/client even after 1–1.5 years of entries, with minimal preparation.
- **Recommended contents:** project/register name and period; clear separation of land/plot opening cost from subsequent construction expenses (when applicable); total expenses, adjustments and net project cost; category/subcategory breakdown (only recorded classifications), monthly timeline, major payments, voucher references, optional receipt index/count (physical invoices filed by V#), prepared/approved signatures; searchable appendix with full voucher/date/description/amount detail; a prominent as-of date and data-quality notes (ambiguous quantities, missing vouchers/attachments if applicable).
- **Truthfulness:** Do **not** claim profit without an independently recorded selling price/revenue or contract value; do **not** invent material quantities, construction stages or contractors from free text. Label unavailable numbers as not recorded. For separate projects, generate separate accurate reports; any cross-project consolidated view must be explicitly labeled.
- **Acceptance:** One-click PDF for selected project; reconciles exactly to register/Excel and opening amount; no double-counting; appropriate behavior for 0, 10, 10,000 entries; long descriptions and multipage annex; professional print layout; report generation read-only; existing PDF and original Excel layout unchanged.

### KB-005 — Ordering and voucher integrity
- Preserve **date-wise chronological order**, with stable same-date tie-breaking matching the server, running balance and exported statements. Do not resort historical data by voucher as the default.
- Voucher is the physical paper document filing reference. Never renumber it silently. Multiple lines sharing a voucher can be legitimate. Voucher sorting/view, if ever added, must be temporary and must not misrepresent running balances.


### KB-006 — Receipt Book PDF and optional project handover annex

**Verified implementation status:** implemented/tested on isolated commit `be1f780`; 12 focused tests pass, visual checks and before/after data/file hashes pass. The two LAN failures and five fixture skips reproduce on clean base `8780e1d`; they remain release-verification gaps. No new product regression found. Integration/release remains blocked on latest approved KB-001/002 source, combined regression and actual signed-update/restart testing. Project File remains pending. The source-backed bullets below describe the original audit baseline, not an instruction to rebuild the new exporter.
- **Current source-backed behavior:** `app.py::build_receipts` exports attached images/PDFs as **individual files in a ZIP** by register, date range or IDs. Missing files are currently skipped in that exporter; do not repeat this silently in the new printable output. `static/app.js` has **Export Receipts (ZIP)** and a PDF report with **Mark entries that have receipts**. The existing `report_pdf.py` does not embed original receipt content in the statement.
- **Requested user workflow:** after months of construction spending, select a project/register, optionally a date range or selection, and click **Print Bills (PDF)** to generate one A4 print-ready file of all attached JPG/PNG/WEBP images and multi-page PDFs; optionally **Project Report + Bills** (existing summary/full statement followed by the indexed bills) for client handover.
- **Order and indexing:** choose an explicit deterministic voucher-based grouping suitable for physical V# folders, with date and stable tie-breaking; handle blank/non-numeric/alphanumeric voucher numbers, legitimate multiple lines per voucher, multiple attachments per expense, adjustments and other registers. No voucher renumbering. An index shows voucher, date, description, amount, filename and page ranges, plus missing-receipt counts; the amounts must not be summed from attachments.
- **Legibility:** preserve source PDF page sequence, proportions, orientation, readability and all invoice content. Orient image photos using EXIF when appropriate; don't crop any bill, obscure original information with header overlays, or reduce small thermal receipts beyond readability. Use sensible A4 layout. Any compact multiple-per-page option must be explicitly opt-in and readable.
- **Safety:** read-only; never compress/rewrite/replace the originals or alter database; local-only desktop export first. Check missing/corrupt/encrypted PDFs and protected files with clear errors and explicit skipped-item summary, not silent partial success. Bound memory/time and test 1, 50, 1000 attachments, page counts and large files. Keep existing ZIP export unchanged.
- **Duplicate attachment handling:** content-identical files can be stored once but legitimately linked to multiple voucher/expense records. Do not silently omit a link from the index. If suppressing duplicate printed pages, explicitly label all referenced vouchers/entries and disclose the reason.
- **Reconciliation:** one consolidated PDF should be verifiably complete; index-to-page references must match actual output. The report section retains existing official accounting totals and does not invent profit, supplier names, verified amounts or categories. Compare PDF to originals visually and independently count all included pages.
- **Delivery approach:** reuse existing `attachments.py`, `report_pdf.py` and UI, adding a focused function/endpoint and regression tests. Integrate only after KB-001/002 P0 import and date fixes have passed.

### KB-008 — Project File (user-confirmed name and physical filing workflow)
- **Approved feature name:** `Project File`. Do not create a parallel heavyweight document-management system.
- **Physical filing truth:** The user files physical bills **by Voucher No. when the bill has a corresponding entry in KharchaBook**. The software must preserve that sequence and original handwritten V# references. Do not reinterpret this as physical folders grouped by document categories.
- **Voucher-linked documents:** Existing expense receipts and invoices remain associated with their original transaction IDs and visible in voucher order. Multiple expense lines may share one voucher. Voucher changes must not orphan attachments; no automatic renumbering.
- **Unlinked supporting documents:** Also accept project records without an expense entry, e.g. inspection card, soil test report, approved drawing or other reference paper. Store these within the **same project** under a simple `Supporting Documents` section. Supporting documents must **not** create fake financial entries or change project totals.
- **Optional cross-link:** A supporting report may be linked to an existing expense (for example the soil-test fee) without reuploading/copying the file, where safe and useful; retaining that record must not depend on the expense staying undeleted.
- **Find and review:** Search or filter by voucher, project, title/filename and document type as appropriate. Show file metadata, attached/unlinked state and a simple optional paper-file reference. Preserve originals in native resolution and support JPG/PNG/WEBP/PDF, existing camera workflow and multi-page PDFs.
- **Print and handover:** Extend planned KB-006 `Print Bills (PDF)` and KB-004 `Project Handover Report` rather than creating competing exporters. Voucher-linked bills come in physical V# order; supporting documents appear in a distinct indexed section; an optional combined print-ready PDF includes summary + detailed statement + indexed bills + supporting documents. Clearly identify which documents were included, missing, corrupted or deliberately excluded.
- **Safety and portability:** Document files, link metadata and their associations must survive encrypted/local backups, verified restores and PC transfer. Never remove or change original files merely because a ledger transaction is edited/deleted; use explicit retention rules and audit history. Keep exports read-only, with accurate index-page references and no silent omissions.
- **Scope:** Project File is **planned, not implemented**. No unrelated APK, Tailscale, remote sync, OCR, online storage service or full ERP workflow. Prefer reusing existing receipt storage, database and PDF reporting where feasible; independently validate schema and delete/restore semantics before coding.
- **Acceptance examples:** (1) Physical V-101 bill immediately maps to voucher V-101 in the selected project; (2) soil-test report can be stored without creating any expense, or linked to existing soil-test fee; (3) after 18 months all records can be searched, backed up/restored and printed in a comprehensible project file without losing originals or changing amounts.

### KB-007 — Android APK (deferred separate project)
- Codex may research Android build, local offline database, receipt capture and robust LAN/Tailscale sync design. A website/WebView wrapper does **not** make Windows-dependent functions work offline.
- Offline transaction identity, retries/idempotency, conflict resolution, physical voucher-number collision avoidance, receipt transfer integrity, authentication and device revocation require a separate reviewed architecture. Do not add APK or remote internet features to the current Windows quality release.

## Development sequence and quality gates

**Gate 0 — Baseline safety**: reproduce on isolated DB copies; record initial row counts/balances/hashes; create a verified backup; do not edit the user's live DB or automatically delete wrongly imported rows.

**Gate 1 — P0 imports (KB-001 + KB-002)**: fix matching and date validation together, because both affect the same preview/commit workflow. Add independent unit/integration tests for legitimate repeats, edited descriptions, vouchers, date confusion and workbook edge cases. Verify import round-trip and Undo Import. No later phase proceeds until these pass.

**Gate 2 — P1 bulk delete (KB-003)**: implement safe selection-based deletion, atomic history, restore of whole batch and receipts, tests for empty selection, >1000 rows, wrong register, rapid repeat click, concurrent edit, cancel and undo.

**Gate 3 — Project File, report and printable receipt pack (KB-004 + KB-006 + KB-008)**: prototype against existing reports and user's sample ledger, then extend current PDF engine minimally. Reconcile total project cost with independently computed source rows, including land/opening cost and adjustments. Confirm readability with nontechnical reader; do not add profit without source data. Implement a minimal **Project File** for voucher-linked bills plus separate unlinked supporting documents; verify search, link stability and backup/restore. Include a separate all-bills PDF and optional handover annex using existing report infrastructure; verify every bill/page is accounted for in the receipt index.

**Cross-cutting gate:** Audit entry editing, quick entry, amount/quantity math, exports, voucher identity, categories, search, receipt linkage, history, backup/restore, signed local-folder update and regression tests after each change. Report `confirmed/fixed/tested/pending` explicitly. Do not claim 100% bug-free.

## Release constraints

No Tailscale/remote or Android work. Keep local-folder signed update method and current architecture. Deliver **only** Windows installer EXE, complete source ZIP (including updated AGENTS/docs), and signed update ZIP; test evidence/changelog in chat. Signing private key never packaged.

## Verification follow-up blockers

- **P0 / existing quality-audit work:** KB-001 import duplication and KB-002 date integrity remain critical and unchanged; this branch does not resolve them.
- **P1 / release-validation gap:** `test_backend.T.test_lan_requires_passcode_and_protects_admin_actions` and `test_v23.V23.test_phone_can_upload_and_view_but_not_admin` both return 503 instead of expected 401 on clean base and feature. Observed response is an upstream connection reset; no confirmed app authorization bypass. Resolve transport and rerun; do not suppress assertions.
- **P1 / legacy compatibility evidence:** four `KB_V1_APP`-dependent tests and one `KB_V21_DIR`-dependent test skip because source fixtures were not supplied. Exact names and severities are listed in `PRINT_BILLS_HANDOFF.md`.
- KB-006 is implemented/tested but not merged or released. KB-008 Project File remains pending; no additional document-management functionality added.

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

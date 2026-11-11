# Project context — read once, do not ask owner to repeat

## Why KharchaBook exists
The owner maintained construction **Plot No. 883 / project** and **General/Home** expenses in simple Excel registers. The initial need was faster recording, correct running totals, the same simple Excel exports, attractive PDF reports, reliable offline Windows usage, and phone entry from the same Wi-Fi. It is **personal-use software first**; not a public commercial product. The owner is not a developer and wants practical results without management overhead. **Construction Brain** is a different, heavyweight project and must not be merged into this app.

A real Excel user later pointed out that they could select six arbitrary Amount cells and immediately see a total, or search an entire construction ledger for `gera`, `bricks`, `chunnai`, `labour`, etc. to see all transactions and combined spending. Research using multiple AI systems helped uncover concrete gaps; v2.4.0 implemented read-only selection and improved search/exports. Do not resurrect already resolved requirements or claim the app now replaces **every** general Excel workflow. Focus on specific expense-ledger tasks.

## Current architecture and capability baseline
Current candidate source version: **2.5.0** (unreleased; stable remains 2.4.0); SQLite schema version **5** (`store.py`); `.kbackup` format 2 for receipt-capable backups (`backup.py`). Versions and actual behavior must be checked in the code before new changes.

- Local Windows installer; Python application with SQLite; UI in `static/` via local HTTP/server and Edge/web rendering with fallback.
- Plot/project and General/Home registers, vouchers, categories/subcategories, Quick Entry, multi-line vouchers, Save & New, description autocomplete, quantity/rate arithmetic, keyboard shortcuts and safe inline editing.
- Running balance and adjustments; financial data remains in SQLite with history, undo, Recently Deleted and guarded imports.
- Original-layout Excel import/export and filtered/period exports; professional full and single-page PDF statements.
- Optional JPG/PNG/WEBP/PDF receipt attachments, mobile camera upload and preview. Attachments reside in application-managed local storage; backup/restore/transfer includes files.
- Two independent backup destinations (e.g. local folder and Drive for Desktop folder), optional encryption, verify/restore, merge/replace and PC-to-PC transfer. **Writing into a Drive folder is not confirmation that Google uploaded it.**
- Optional local-Wi-Fi phone browser access with passcode. Access uses trusted private LAN HTTP, not end-to-end HTTPS across the LAN. Do not expose publicly.
- Signed automatic updates from **either a chosen local folder or an HTTPS address**; owner favors local-folder selection. Ed25519-signed update manifest is NOT Windows Authenticode code-signing.
- v2.4: numeric Amount/Qty selection with immediate read-only statistics; desktop click/drag/Ctrl/Shift and mobile long-press; filtered result totals separate from selection totals; exact amount search, description/voucher/category/subcategory text search, explicit comma/pipe OR variants; optional unit input; quantity ambiguity shown, not rewritten; category summary; filtered exports and fixed period brought-forward; earlier mobile history access.

## Why these details matter
### Accounting semantics
- Plot original columns, exactly: `Date | Voucher no. | Discription | Qty | Dr | Cr | Total Amount` (the legacy spelling **Discription** is intentional). Plot expense is recorded under **Cr**; adjustments under **Dr**; cumulative Total is `Cr - Dr` with appropriate opening/brought-forward context.
- General original columns, exactly: `DATE | DISCRIPTION | AMOUNT | TOTAL`.
- Full original exports must remain unchanged; **filtered/period** exports have their own explicit semantics. A carried-forward balance is a context row **not an expense**; verify Excel closing balances against independent transaction totals and PDF.
- App's signed transaction amount: expense positive, adjustment negative. The cumulative balance is not a transaction. Amounts are whole rupees in current app; Qty may include decimals.
- A **Voucher Number (V#)** connects digital entries to paper invoices: number handwritten on originals, invoices stored in V# order. Several voucher lines may share a V#. Do not auto-renumber or infer duplicates from voucher alone.
- Material search example: `gera` finds exact matching descriptions/other indexed text; `gera, gaira` is explicit OR to catch variants. Never silently merge unlike products or infer supplier/item tags without evidence.
- Qty without reliable context: historical `Qty 1` with no rate/unit is ambiguous. The app may label it *unverified*, but must preserve the stored value. Do not sum across unlike units or infer missing quantities. Optional units may be entered like `50 bags`.

### User experience and constraints
- Users must be able to answer, without exporting first: *What is the total of these six specific payments?*, *How much was spent on three Gera deliveries?*, *How many bricks of reliably recorded same-unit quantities?*, *Where is the paper bill for V# X?*, *What is the closing balance for a selected month?*
- Keep premium, calm, light/dark, responsive UI. Preserve fast entry and mobile usability; don't add checkboxes/dialogs everywhere or build a spreadsheet formula engine.
- In chat, use Roman Urdu/plain language for owner guidance and concise action steps. For implementations, clear English technical instructions/tests are appropriate.

## Historical source materials
The owner's **three original Excel sample registers** were used in early development. They are **not bundled** in this source ZIP (to avoid exposing private records); request them separately only if exact workbook comparisons beyond tests are necessary. Do not claim to have examined the originals otherwise. `CHANGELOG.md` documents evolution; `docs/AUDIT_REPORT_2.3.1.md` is historical, not the latest product status. Research PDFs outside this archive are input references, not authoritative source code.

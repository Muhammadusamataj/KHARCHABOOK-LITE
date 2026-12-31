## Windows 2.9.10 released - 2026-12-31 (Windows sequence 86; Android 1.1.4 sequence 30 carried): accurate material rates, Fix Voucher Sequence & multi-provider Cloud AI

Added Pakistan-standard display metadata in `windows/site_stock.py` (`_rate_display`, keeping existing `average_rate` API values untouched) and unit-aware rate/qty formatters in `windows/static/stock_simple.js`: Bricks display per 1,000 (with per-brick rate underneath), Steel at 1 ton or more displays in tons and per ton (with kg total and per-kg rate underneath), and fractional rates show exact units without rounding to integers. Added one-click **Fix Voucher Sequence** (`missing_vouchers.resequence_preview`/`resequence_apply`, `/api/vouchers/resequence`, tabbed UI in `missing_vouchers.js`, linked in Register Tools -> Check and All Tools) with chronological `by_date`/`each` numbering, optional date lock protecting older physical voucher files, inline manual edit, paired phone reservation checks, and single-batch Change History undo. Expanded `windows/saathi_ai.py` to 5 cloud providers (Gemini, Claude, ChatGPT/OpenAI, OpenRouter, Groq), surfaced Cloud AI API keys directly at the top of **Settings > AI assistant** (`features.js`), added **My Rules for AI (Mera Tareeqa)** personal instructions (`POST /api/saathi/cloud/rules`, injected into system prompts) and **Cloud Vision** bill/parchi photo reading (`POST /api/saathi/bill-photo`, `saathi.bill_photo`, falls back to local Windows OCR when off). No schema change (data format 14). Published `windows-v2.9.10` (Latest, 7 files, Android 1.1.4 seq 30 / code 129 carried byte-for-byte): Setup `0448a0ec…294aa7`. Verification: Python suite 96/96 + `test_release_2910` & `test_saathi` 22/22 OK (after making `rules()` optional for minimal stub `Cloud` objects and fixing fixture setup), Edge e2e 4/4 PASS (`e2e_easyaccounting`, `e2e_accounting`, `e2e_windows_daily_integration`, `e2e_saathi`), `check_build_version.py 2.9.10` PASS, PyInstaller + NSIS PASS, Windows Sandbox 2.9.9 -> 2.9.10 PASS, `verify_public_release.py` PASS (seq 86, 2.9.9 offered 2.9.10).

## Windows 2.9.9 released - 2026-12-31 (Windows sequence 85; Android 1.1.4 sequence 30 carried): one-page material totals, register search quantities & Ask unit inference

One-page "Materials bought" summary bar mounted directly at the top of every Plot register (material qty chips, click to expand full Qty/Rs table, click row to filter below) and a "Total bought" line on Overview alongside stock left on site. Plot register Search bar now shows filtered quantity totals per normalized unit beside the filtered rupee total and under the Qty column (including empty-unit entries and Water Bowsers). Simple Stock page gained a "Total bought (from your entries)" summary table and total spent per card, including Water Bowsers via `WATER_BOWSER_RE`/`BOWSER_QTY_RE` while keeping physical stock-left counts unchanged. `windows/ask.py` now infers units for empty-unit entries when unambiguous (plus `bowser`/`bouzer`/`bozer`/`tanker`/`brick`/`bricks`/`eent` synonyms). No schema change (data format 14). Published `windows-v2.9.9` (Latest, 7 files, Android 1.1.4 seq 30 / code 129 carried byte-for-byte): Setup `6523ee9c…e94f69`. Verification: Python suite 98/99 OK (4 skipped; synthetic fixture typo fixed in `test_material_totals_299.py` and re-run 2/2 OK), Edge e2e 3/3 PASS (`e2e_easyaccounting`, `e2e_accounting`, `e2e_windows_daily_integration`), `check_build_version.py 2.9.9` PASS, PyInstaller + NSIS build PASS, Windows Sandbox 2.9.8 -> 2.9.9 PASS (data/IDs/vouchers/timestamps/Rs 11,050/receipt+doc SHA/backup/rollback/shortcuts/dialogs), `verify_public_release.py` PASS (seq 85, 2.9.8 offered 2.9.9; initial runs hit GitHub CDN `.sig` switchover, fresh rerun PASS).

## Windows 2.9.8 released - 2026-12-27 (Windows sequence 84; Android 1.1.4 sequence 30 carried): faster updates, Ctrl+K Quick Jump & UI/UX polish

Settings > Software Updates loading hang fixed (both `checking` and `staging` auto-poll on a single cleared 800 ms timer; background `?async=1` Check with instant busy feedback; 30 s mtime-keyed Safety backup scan cache). Smart Quick Jump inside `Ctrl+K` (registers, tools and quick actions). UI/UX polish (wider desktop `.sheet.xwide` up to 1180px, `K.toggleDensity()` Compact/Comfortable switch, clearer Stock vs Construction stock subtitles, shimmer/busy/hover transitions). Published `windows-v2.9.8` (Latest, 7 files, Android 1.1.4 seq 30 / code 129 carried byte-for-byte): Setup `762f451e…13062`. Verification: Python suite 118/118 OK (4 skipped; 20k entries `/api/dashboard` 151 ms), Edge e2e 3/3 PASS (`e2e_easyaccounting`, `e2e_windows_daily_integration`, `e2e_accounting`), PyInstaller + NSIS build PASS (2m09s), Windows Sandbox 2.9.7 -> 2.9.8 PASS (1m16s), `verify_public_release.py` PASS (seq 84, 2.9.7 offered 2.9.8; first run right after upload caught CDN switchover, rerun PASS).

## Windows 2.9.7 released - 2026-12-27 (Windows sequence 83; Android 1.1.4 sequence 30 carried): full audit fixes and cross-module independence

All verified audit findings (High/Medium/Low) fixed plus the remaining 7 cross-module edit/delete/archive/convert locks removed with the detach pattern (`store.delete_selection`, `construction_stock.follow_expense_edit` auto-detach, `construction_stock.detach_bill`, `payables.convert_paid`/`settle`/`correct`, `payroll.save` + UI, `estimates.update`/`archive`). Reverted unreviewed invoice/credit income fallback back to `4000 Income` per Rule Zero. Published `windows-v2.9.7` (Latest, 7 files, Android 1.1.4 seq 30 / code 129 carried byte-for-byte from live): Setup `b4f17243…f8f66`. Verification: Windows Python suite 287 tests (re-run 47/47 OK after Rule Zero revert), phone sync subset 49/49 OK, Android JS tests 11/11 PASS, 3 required Edge e2e PASS, PyInstaller + NSIS build PASS, Windows Sandbox 2.9.6 -> 2.9.7 PASS (all data/voucher/SHA/backup/rollback/shortcut/dialog checks), `verify_public_release.py` PASS (sequence 83, 2.9.6 offered 2.9.7).

## Windows 2.9.6 released - 2026-12-19 (Windows sequence 82; Android 1.1.3 carried): linked entries stay the owner's

Owner: "har cheez independent ho, aik doosry se data share kare par aik doosry par dependent na ho" - a register entry must stay editable/deletable even when stock, stage, a supplier bill or an advance is linked. One release `windows-v2.9.6` (Latest, 7 files, Android files byte-for-byte from 2.9.5): Setup `53eaac76…bc55`. `construction_stock.detach_entry` removes an unused stock booking or keeps the stock history and drops only the ownership links; a stage line keeps its cost; bill payments unlink with their compensating journal; advances detach with a reversed advance journal. Fixed the 500 FOREIGN KEY after Remove from stock (the construction replay record kept the deleted entry alive). This batch also carries the audit fixes in Merge/backup, phone sync, Ask, Books Assistant, My Pages, Excel import, receipt reading and simple Stock, each with a regression test. Tests: `--full` run - every Python/JS suite PASS (the 2-hour wrapper stopped during e2e with no failure), release e2e subset PASS (demo re-ran alone), Sandbox 2.9.5 -> 2.9.6 PASS, verify_public_release PASS (sequence 82, 2.9.5 offered 2.9.6).

## Windows 2.9.5 released - 2026-12-13 (Windows sequence 81; Android 1.1.3 carried): Mark an entry Unpaid and keep it in the register

Owner: an entry turned Unpaid disappeared from the register (it moved to Payables as a supplier bill), Payables itself did not open from All Tools, and a Construction-stock-linked entry could not be marked unpaid at all (material was already used). Finished from kiro-paid-unpaid's half-done work (owner: "jo reh gya kaam uska pora krdo tum abb"; its session stopped at 01:40). One release `windows-v2.9.5` (Latest, 7 files, Android files byte-for-byte from 2.9.4): Setup `820d6395…e6eec`. Simple Paid/Unpaid marker on an entry (form Payment status or row menu Mark as Unpaid / Mark as Paid; app_meta `expense_unpaid:`, full history rows so Change history Undo works, carried by backup merge and restore, phone rows with ROWS_SCHEMA 3, Unpaid chip and unpaid total on the phone; the entry, its amount and the register total never change; the only way to mark a stock-linked entry unpaid). Fixed: All Tools account sheets (Payables, Receivables, Credit notes, Cash & bank, Bank reconciliation) did nothing when their register was already the open one (PR #171); the Sunday weekly card had no Roman Urdu line. PR #172 and this release PR. Tests: check_all quick suite 91 passed/0 failed/1 skipped; the runbook Python list plus sync 234 OK/4 skipped; Edge 6/6 (3 required + all_tools, language, unpaid_marker); Sandbox 2.9.4 -> 2.9.5 PASS; verify_public_release PASS (sequence 81, 2.9.4 offered 2.9.5).

## Windows 2.9.4 released - 2026-12-12 (Windows sequence 80; Android 1.1.3 carried): Stock counts each delivery once

Owner: the simple Stock page counted deliveries twice (entries + earlier Construction Stock records), earlier records could not be changed, and a site count of 0 was refused. One release `windows-v2.9.4` (Latest, 7 files, Android files byte-for-byte from 2.9.3): Setup `c36133ea…7a14`. Came = entries only; earlier deliveries listed as not counted (Count it too / Don't count, app_meta `site_stock_v1` ignore/keep, carried by backup merge); earlier stage uses Edit (replaces) / Remove / Count again; Change on entry lines; site count accepts 0. PR #169. Tests: Windows Python suite, stock/construction tests, key screen tests, CI PASS; Sandbox 2.9.3 -> 2.9.4 PASS; verify_public_release PASS (first run right after publishing hit GitHub's latest-link switch; rerun PASS). Next: unpaid entries stay in the register with status Unpaid (owner decision 2026-12-12: in register and in totals, cash only on payment).

## Windows 2.9.3 + Android 1.1.3 released - 2026-12-12 (Windows sequence 79, Android sequence 29): updates arrive by themselves

Owner: "app open kry toh sb ready ho", "har 1 minute", "hn auto download install ho", plus fixes found while using 2.9.2. One release `windows-v2.9.3` (Latest, 7 files): Setup `e8eca510…e55b`, APK `89407384…7e90` (code 128, certificate `85779dc7…25bb` unchanged). Update check 15 s after start then every minute (signature file only; list on change/start/every 6 h), also in the tray; auto download + auto install by default (one-time move from ask/daily, Off stays off); tray install when no window is in use (`start_install(background=True)`, reopens with `--tray`); pre-update backup tolerates already-missing receipt files (`recovery.preflight(..., allow_missing_attachments)`), install failures logged; Weekly report and Entries without a voucher number fixed (doubled `/api/`); My Pages editor after Save fixed; sidebar one scroll area, Accounts and Needs Attention moved to All Tools. Phone checks 15 s after opening, then every minute on screen (checked on the owner's phone). PR #168. Tests: quick suite, all Windows e2e (chunks) and updater tests PASS, Sandbox 2.9.2 -> 2.9.3 PASS, verify_public_release PASS. Known: android `screens.mjs` 1.0.24 My Pages step fails since 2026-12-12 on released 1.1.2 too (page renders; the test misses it) - to fix next.

## Windows 2.9.2 + Android 1.1.2 released - 2026-12-11 (Windows sequence 78, Android sequence 28): simple Stock, All Tools, Roman Urdu, payment status

Owner asked for features to be easy to find, an English / Roman Urdu toggle (screens and PDFs, PC and phone), changing Paid/Unpaid after saving, a fix for Construction Stock not opening, and a simple stock record ("ijazat hai release ki"). One release `windows-v2.9.2` (Latest, 7 files): Setup `324d6160…4b53`, APK `3270f14b…6169` (code 127, certificate `85779dc7…25bb` unchanged). Simple Stock page (`windows/site_stock.py`, `static/stock_simple.js`, app_meta `site_stock_v1`, carried by backup merge); Construction Stock lists old short batches instead of locking (`construction_stock._KNOWN`); `payables.convert_paid`; All Tools (`static/tools.js`), Reports library, Rate summary menu item; Roman Urdu (`static/i18n.js`, `windows/i18n.py`, `android/src/core/i18n.js`, dictionaries `i18n_ur.json`); bank-slip amounts and table PDFs from PR #165. PR #166. Tests: full suite in chunks PASS (three passed alone: one real sidebar overlap fixed), Sandbox 2.9.1 -> 2.9.2 PASS, packaged smoke PASS (Roman Urdu PDF), phone test on the owner's phone in the separate pairing-test app (Roman Urdu screens and PDF share; missing phone strings found and fixed), test app removed.

## Windows 2.9.1 + Android 1.1.1 released - 2026-12-11 (Windows sequence 77, Android sequence 27): site tools

Owner chose plan items 1-7 after the competitor audit ("sary bna lo phir test krty rehna"). One release `windows-v2.9.1` (Latest, 7 files): Setup `b9933c5c…0196`, APK `4718b214…6b6c` (code 126, certificate `85779dc7…25bb` unchanged), ZIP `4d196d5f…`. Stage Hisaab on the phone, rate summary (Construction Stock, phone, My Pages `rate`), budget alerts at 80/100% on the Overview and phone Home, weekly report, Send (WhatsApp) PDF on the phone, entries without a voucher number (preview then number), stuck-on-phone list. The full suite found four real bugs before release (Overview wrote to the books through the Plot budget's head report -> "database is locked"; phone Needs attention crashed when entries lacked a voucher; register PDF used a shadowed `today`; Settings redrawn after snapshot refresh). Gates: check_all on the release tree in chunks (the single run was stopped by Claude Code for low PC memory at 118/118 PASS; the rest 20 Windows e2e + 15 Android PASS, zipread skipped as usual); packaged smoke; Sandbox 2.9.0 -> 2.9.1 PASS; owner's phone (vivo V2427, wireless debugging) in the separate `pairingtest` package with a disposable test PC: Stage Hisaab, weekly report, real Android share sheet with the PDF (valid %PDF-1.4), test package removed, the owner's app untouched. Pending: #8 handwritten receipts (first look: the Windows reader found no amount on 24 owner receipts; bank-slip screenshots miss the big bold amount: easy retry-at-smaller-size fix; handwriting needs a better OCR, owner decision), #9 Urdu (scope first).

## One project folder, main up to date - 2026-12-07

Owner asked for a single clean folder. `J:\KharchaBook` now holds `source` (the only checkout of `main`), `DevTools`, `Release` (2.8.5 / 1.0.20 files, hashes verified) and `Backups` (newest backup only). The old work folders, archives and duplicate checkouts were deleted. On GitHub, branches with a PR or already merged were deleted. PR #137 merged the unreleased Windows 2.8.6 / Android 1.0.21 work into `main` (full check_all: 131 PASS, 0 FAIL). Status and rules for every agent: [AGENTS.md](AGENTS.md).

## Windows 2.9.0 + Android 1.1.0 released - 2026-12-11 (Windows sequence 76, Android sequence 26): KharchaBook is now Diwan-e-Hisaab

Owner chose the name Diwan-e-Hisaab and the Mohr seal logo (2026-12-08) and asked for one release with the register bar fix, a new Overview and the receipt fix (PR #161). One release `windows-v2.9.0` (Latest, 7 files): Setup `8375302f…2d7a`, APK `8444b7dc…3cca` (code 125, certificate `85779dc7…25bb` unchanged), ZIP `19f013cc…`. Only the shown name and logo changed: window, Setup, shortcuts, exports (`Diwan_*`), manual backup names, phone app name, icons and splash. Kept on purpose: data folders and file, program folder, `KharchaBook.exe`, Setup and asset file names, `com.kharchabook.lite`, pairing/discovery/feed protocol strings, automatic backup and AI folders. Setup deletes the old "KharchaBook Lite" shortcuts. Register top bar is one row: Books Assistant (Plot), Construction/Project menu (stock, schedule, project picture, supporting documents), Export menu, Project Tools, Add Expense. Overview: one tasks card (tidy-ups + needs attention), slim Ask line, Total spent with This month and Today, Owed to suppliers from open payable bills (`dashboard().owed`), registers panel, chart and recent entries. Gates: full check_all 151 pass, 1 skip (zipread, then run on the signed ZIP: 2/2); staged 1/1; packaged exe smoke (2.9.0, title, assets served); Sandbox 2.8.15 -> 2.9.0 PASS incl. new shortcut-rename check (scroll.cjs now opens the Construction menu); owner's USB phone (vivo) in the separate `pairingtest` package with a disposable test PC: new name and icon, Home, register, Needs attention, sync Rs 67,800 matched, a phone receipt added to a PC entry reached the PC with the same SHA-256; owner's `com.kharchabook.lite` untouched, test package removed. verify_public_release PASS; public Android feed byte-identical (sequence 26) and the public APK hash matches. The big ZIP upload broke twice on a flaky connection: the release was made as a draft, the ZIP uploaded alone, then published.

## Windows 2.8.15 + Android 1.0.24 released - 2026-12-10 (Windows sequence 75, Android sequence 25): My Pages

Owner asked for "Mere Pages" and chose "Windows + phone ek saath" and "app rules + AI when on". One release `windows-v2.8.15` (Latest, 7 files): Setup `60316cc5…dd25`, APK `d7c8d179…cfc70` (code 124, certificate `85779dc7…25bb` unchanged), ZIP `38e26db6…`. The owner writes what to see; the app builds a read-only page (total, bar chart, table, entries) from a page spec (never code): `windows/pages.py` (normalize, rules parser `from_words`, `compute` over the register rows, stage pages from the Construction Stock report, saved pages in `app_meta` key `my_pages`, no schema change), `windows/pages_ai.py` (the Assistant's cloud AI or the owner's AI server returns a spec under a JSON schema; only the words and category / stage names are sent; `check()` filters the answer; on failure the rules' page is used), routes `/api/pages*`, sync route `pages_list`, `static/mypages.js` + `mypages.css` (+ New › Page; saved pages in the sidebar, hidden until one is saved so Registers keep their room). Phone: `android/src/core/pages.js` is a line-for-line port (`test/pages.mjs` requires identical pages to the Python on 464 cases), My Pages screen on Home (phone pages offline + the computer's pages after sync; stage pages show the computer's snapshot). Two problems found by the full e2e run and fixed before release: the sidebar list squeezed Registers to 0 px on a 720 px window, and asking for the list before the PIN-lock gate made a locked window reload in a loop. Gates: Windows Python+JS 74/74; Windows e2e 63/63 (run in 6 chunks; e2e_construction_stock failed once when the app's 15-second window report landed inside its no-writes window, passed alone); Android 15/15 (screens 30/30, pages.mjs parity 464 cases) + zipread 3/3 on the signed ZIP + staged 1/1; packaged exe smoke (version, My Pages preview, files served); Sandbox 2.8.14 -> 2.8.15 PASS 13/13; owner's USB phone (vivo V2427) in the separate `pairingtest` package with a disposable test PC: two computer pages arrived after sync with the right totals, a phone page made, saved and removed, no sideways scroll; the owner's `com.kharchabook.lite` 1.0.23 untouched, test package removed. verify_public_release PASS; public Android feed byte-identical (sequence 25) and the public APK hash matches.

## Android 1.0.23 released - 2026-12-09 (Android sequence 24; Windows 2.8.14 carried)

Owner asked for the phone to get the same FreshBooks-like look as Windows 2.8.14 and approved the screenshots. `android-v1.0.23` (Latest), APK `c91bcd36…6fbe` (code 123, certificate `85779dc7…25bb` unchanged), ZIP `dec5cb3b…`. Colour layer `android/www/freshbooks_style.css` + layout layer `android/www/freshbooks_layout.css`: dark green top bar on every screen (sticks just below the status bar; the status area keeps the page colour), round green Add tab kept inside the bottom bar (owner), Home summary cards (`fb-kpis` in Home(): total across registers, projects, general, waiting to sync), roomier rows and round pills. Books Assistant card and button from 1.0.22 kept. Gates: Android checks 13/13 + zipread on the signed ZIP + screens 29/29; owner's USB phone (vivo V2427) in the separate `pairingtest` package with a disposable test PC: new look, Assistant card, Add inside the bar, a phone entry saved and synced to the PC; the scroll check found the bar sliding under the status bar, fixed and re-checked; the owner's `com.kharchabook.lite` 1.0.21 untouched. Public feed verified anonymously (signature, sequence 24, APK hash); Windows verify_public_release PASS.

## Android 1.0.22 released - 2026-12-09 (Android sequence 23; Windows 2.8.14 carried)

Owner chose "Separate Assistant inside the phone" (works offline). `android-v1.0.22` (Latest), APK `d42363b2…e973c65a` (code 122, certificate `85779dc7…25bb` unchanged), ZIP `8437c218…12ceb4`. Books Assistant on Plot registers (and a Home card): Roman Urdu / English words or a bill photo (ML Kit) become a draft of phone entries the owner saves; purchases `Material › <item>` "<item> <qty> <unit> @<rate>", labour "<who> — <sub-stage>" with `Stage: <stage> - <sub-stage>` in the note, the same entries the computer's Assistant writes; last rate offered, known names matched, answers from the register copy, weekly check, undo of the last save while the entries are only on the phone. Stock use, counts, corrections and contracts are told to be done on the computer. Code: `android/src/core/saathi_words.js` (port of `windows/saathi_words.py`; `test/saathi.mjs` runs the Python parser on 106 sentences and requires identical intents), `android/src/core/saathi.js`, Assistant screen in `src/main.js`. `windows/tests/test_saathi_phone.py`: after sync the computer's "What is missing" puts the phone's cement into stock and the mason's pay into the Raft cost. Includes PR #154 (Settings: only "Check for updates"). Gates: Windows Python+JS 73/73, Windows e2e 62/62 (run in chunks: full runs were stopped twice by Claude Code for low PC memory), Android 13 + zipread 3/3 on the signed ZIP + staged 1/1, screens 29/29; owner's USB phone (vivo V2427) in the separate `pairingtest` package with disposable data: save, last rate, undo, answer, ML Kit bill read 187 ms, all PASS (owner's app untouched, test package removed); verify_public_release PASS (Windows 2.8.14 seq 74 byte-for-byte); anonymous Android feed: sequence 23, 1.0.21 offered 1.0.22 with the APK hash.

## Windows 2.8.14 released - 2026-12-09 (Windows sequence 74; Android 1.0.21 carried)

Owner asked for a FreshBooks-like look beyond colours ("rang ke ilawa bhi"), chose all four parts, approved the screenshots ("ok"). New layout layer `windows/static/freshbooks_layout.css` (after the colour layer): dark sidebar with a **+ New** menu (`data-action="new-menu"` in `app.js`), Overview totals as summary cards (same `.qp-hero-*` classes, `display:contents` grid), Recent Transactions before Spending by Register, a register **Status** column with pills (`statusPill()`; backend `payables.entry_status()` adds `pay` = partial / needs_review / paid to `/api/ledger/` items), and New/Edit Expense as a full page beside the sidebar on desktop (>860 px). No schema change (data format 14). Tests: `test_payables` and `e2e_payables` compare the books without the `pay` field and assert the pill. Gates: Windows Python+JS 72/72; Windows e2e 62/62 (e2e_ai_models passed on rerun, unrelated); packaged smoke folder + prod PASS; Sandbox 2.8.13 -> 2.8.14 PASS 13/13; verify_public_release PASS. Phone look follows after Android 1.0.22 (Assistant) ships.

## Windows 2.8.13 released - 2026-12-09 (Windows sequence 73; Android 1.0.21 carried)

Owner asked to improve Books Assistant ("sb krdo"). It now answers questions from the books ("raft pe kitna kharcha hua?", "cement kitna bacha?", "Baber ko kitne diye?"), remembers the last rate and known names, does a weekly check, drafts purchases from a printed bill photo (Windows OCR on the PC; the photo is attached after saving), and undoes its last save after a confirm while nothing else has changed. Setup `13ae8fc3…be0809`. Full checks 146/147 + 1 skipped (one unrelated timing failure passed alone); Sandbox 2.8.12 -> 2.8.13 PASS. Next: Books Assistant on the phone (Android 1.0.22, USB phone test first). Coordinated with source-d3, whose layout redesign follows as 2.8.14.

## Windows 2.8.12 released - 2026-12-09 (Windows sequence 72; Android 1.0.21 carried)

Owner asked 2026-12-08 whether Check for Updates must show that updates come from GitHub: no. Software Updates now says "KharchaBook official updates (signed)", the address sits under a closed Advanced fold, and a new install starts with the official address. Setup `c1bfbc55…9c70b727`. Checks 131/0; packaged smoke PASS; Sandbox 2.8.11 -> 2.8.12 PASS; verify_public_release PASS. The phone side (only "Check for updates", PR #154) ships with Android 1.0.22 after the USB-phone test; Google Play (planned) will drop in-app self-update.

## Windows 2.8.11 released - 2026-12-08 (Windows sequence 71; Android 1.0.21 carried)

Owner request 2026-12-08: the Plot button had an Urdu name in an English app ("ajeeb lgta hai adhi chezei roman urdu mn"). The button is now **Books Assistant**; it answers in Roman Urdu when the owner writes Roman Urdu and in English when the owner writes English, with English sentences understood offline too. A full Roman Urdu / English toggle for the whole app stays a later, separate job (only when every screen is translated). Setup `67a17dfc…bee430e`. Checks 142 passed / 1 skipped (the update gate re-ran PASS after the version bump); Sandbox 2.8.10 -> 2.8.11 PASS. Next: Hisaab Saathi on the phone (1.0.22).

## Windows 2.8.10 released - 2026-12-08 (Windows sequence 70; Android 1.0.21 carried)

Owner report 2026-12-08: "demo mode toh ni chl rha ... lock se pora software lock horha hai amounts bhi hide honi chahiye" (demo: "wohi orignal window khul ati h"; choice: hide when the app opens). Hide amounts (sidebar; PIN to show; optional hidden every time the app opens; exports/print/backup download refused while hidden) and Show demo in the same window, since the 2.8.8 demo window opened behind the locked one. Setup `e704d1e9…89bbdd5a`. Full checks 128 + 1 rerun PASS; packaged smoke PASS; Sandbox 2.8.9 -> 2.8.10 PASS; verify_public_release PASS. Limits: receipt photos are not masked, the PIN does not encrypt the data file.

## Windows 2.8.9 released - 2026-12-08 (Windows sequence 69; Android 1.0.21 carried)

Owner request 2026-12-08: "yehi kaam jo tum se krhwa rha hu bta k software ni krskta" -> Hisaab Saathi now does the corrections Claude made by hand that day (item renamed, cost moved to its stage, issued quantity, duplicate purchase out of stock, contractor total) from plain words, plus "meri entries check karo". Setup `f45b9052…ff24703`. Checks 141 passed / 1 skipped; Sandbox 2.8.8 -> 2.8.9 PASS; verify_public_release PASS. The owner's own figures and open items are kept outside git in `J:\DevEnv\projects\KharchaBook\OWNER_DATA_GUIDE.md` (the repo is public). Next: Windows 2.8.10 (seq 70, hide amounts + same-window demo, other agent), Hisaab Saathi on the phone (1.0.22).

## Windows 2.8.8 released - 2026-12-08 (Windows sequence 68; Android 1.0.21 carried)

Owner request 2026-12-08: "agr koi mujhse kehta h k demo do software ka toh mn chahta hu mera asal data safe rhy or amounts bhi". PIN lock (Settings > Privacy & Demo; Lock in the sidebar or Ctrl+L; forgot-PIN by Windows Hello or the recovery code) and Show demo (a separate sample book in its own window while the real books stay locked). The PIN hides the books inside the app; it does not encrypt the data file. Setup `d3bda851…e0bd2c`. Checks 127/0; packaged demo window smoke 21/21; Sandbox 2.8.7 -> 2.8.8 PASS; verify_public_release PASS. Later (owner-approved): online forgot-PIN, Android demo, data-file encryption.

## Windows 2.8.7 released - 2026-12-08 (Windows sequence 67; Android 1.0.21 carried)

Owner requests 2026-12-08: "raft likhta hu search mn ... total bags" (stage search), bricks entry "delete ni horhi linked to stage" (Remove from stock), "voucher auto generate" with a week's entries sharing one date and voucher. Before the release the owner's Plot 883 stock was corrected through the app's own Stock route after a verified backup (rait 1 and crush 1 to Lean / PCC, crush 2 and steel 8,372 kg to Raft, gera 9 moved from Lean to a new Compaction sub-stage with a correction reason). Setup `ebe6a835…e529c1`. Checks 125/0; Sandbox 2.8.6 -> 2.8.7 PASS; verify_public_release PASS. Next: the owner installs 2.8.7, then the duplicate bricks purchase (2 Nov, V2, Rs 200,700) is removed from stock and deleted; bricks used for the site store when the owner knows the count; Hisaab Saathi on the phone (1.0.22).

## Windows 2.8.6 + Android 1.0.21 released - 2026-12-08 (Windows sequence 66, Android sequence 22)

Owner-approved (2026-12-07/08: Hisaab Saathi "Poora Hisaab Saathi", cloud AI first with the own server as backup; release "inn features ksath krdena release ur publish", scope "Abhi Windows Saathi", "tum krdo"). Hisaab Saathi on Windows Plot registers: the owner writes in plain Roman Urdu/English what came, what was used on which stage and whom they paid; a draft is shown line by line, unclear figures are asked (8.5 kg or ton, which purchase), every number is one the owner typed or the books hold, and nothing saves until "Theek hai, save karo". Also the UI audit, about twice as fast saves, Payroll edit/inactive/remove and the Android 1.0.21 fixes. Setup `ddf1307c…88007d`, APK `4b5c4b5d…43d28e25` (certificate unchanged), Android ZIP `2598157c…204280fc`. Windows checks 121/0, Android 12/0 + zipread + staged; Sandbox 2.8.5 -> 2.8.6 PASS; verify_public_release PASS; public Android feed PASS. Next: Hisaab Saathi on the phone in Android 1.0.22 (after a USB phone test), then "Mere Pages". Evidence: `J:\DevEnv\projects\KharchaBook\QA\Windows-2.8.6-Candidate`, `QA\Android-1.0.21-Candidate`.

## Windows 2.8.5 + Android 1.0.20 released - 2026-12-04 (Windows sequence 65, Android sequence 21)

Owner-approved (2026-12-04, "AI har sawal ka jawab de", "train karo jahan kamzor hai", "guide bana do", release "ijazat h"). On the owner's AI server: routine questions, spending explained from Ask's exact figures with unchecked amounts marked, the built-in guide (`windows/static/ai/kharchabook-guide.md`) and the owner's `AI notes.txt` read by the AI, Right/Wrong + corrections saved to `ai-feedback.jsonl` and reused as examples; phone Ask the guide gets the same. Setup `697c5be4…7164221`, APK `f6b2ec86…48cb69ff` (certificate unchanged), Android ZIP `2c8620cc…468fd3e`. Checks 131 passed / 0 failed, run in groups because the PC ran low on memory; Sandbox 2.8.4 -> 2.8.5 PASS; verify_public_release PASS; public Android feed PASS. Next: real fine-tuning on collected corrections only with the owner's OK (needs a GPU). Evidence: `J:\KharchaBook_Dev\QA\Windows-2.8.5-Candidate`, `J:\KharchaBook_Dev\QA\Android-1.0.20-Candidate`.

## Windows 2.8.4 + Android 1.0.19 released - 2026-12-04 (Windows sequence 64, Android sequence 20)

Owner-approved (2026-12-03 and 2026-12-04): Tailscale away-from-home sync (Settings > Phone Access switch, off by default; sync-only listener on the confirmed tailnet address; one new QR scan), the owner's own AI server for the AI guide (Ollama on the tailnet, private addresses only, only the question and help note sent), and Android Ask the guide (phone asks the PC over the sealed sync channel). Setup `f9d92c06…b10fc9`, APK `bcfbc87c…72e74c` (certificate unchanged), Android ZIP `9a9bb833…826c33`. Full checks 130 passed / 0 failed / 1 skipped (zipread then 3/3 on the signed ZIP); Sandbox 2.8.3 -> 2.8.4 PASS; verify_public_release PASS; public Android feed PASS. The AI server was also checked against the owner's real Ollama (qwen2.5:7b over Tailscale, 36 words/s). Real-phone check: the owner will do it. Evidence: `J:\KharchaBook_Dev\QA\Windows-2.8.4-Candidate`, `J:\KharchaBook_Dev\QA\Android-1.0.19-Candidate`, `J:\KharchaBook_Dev\QA\Windows-2.8.4-AI-Server`.

## Windows 2.8.3 released - 2026-12-03 (sequence 63)

Owner-approved (2026-12-03) shorter phone browser sessions: signed out after 7 days without use (was 30) and at least every 30 days (was 90). Android 1.0.18 carried byte-for-byte. Setup `a7213a22…9d6b53`. Full checks 126 passed (the live-feed update gate timed out once while GitHub was slow under load; it passed 4/4 alone); Sandbox 2.8.2 -> 2.8.3 PASS; verify_public_release PASS. PR #130 closed (superseded). Evidence: `J:\KharchaBook_Dev\QA\Windows-2.8.3-Candidate`.

## Windows 2.8.2 + Android 1.0.18 released - 2026-12-03 (Windows sequence 62, Android sequence 19)

Released by Claude alone (owner decision 2026-12-03) as one combined release `windows-v2.8.2`: the 2.8.1 deep-audit fixes (accounting, data, Ask/assist, updates/AI/security), editable stage-linked entries (data format 14), PR #126 maintenance, Android 1.0.18 audit fixes (H1 PIN proof, H9-H12, M2, M3, L8, L9), PR #129 phone parity (quick entry, offline export, receipt ZIP, appearance) with review fixes, and the safe parts of PR #130 (LAN login counted before hashing, generic phone 500, trusted Wi-Fi notices; shorter sessions and its receipt rule left out). Tailscale and relay stay off. Setup `62088ad3…86fd2c`, APK `9ee69777…39ab72` (certificate unchanged). Full checks 127 passed / 0 failed; zipread 3/3 on the real 491 MB ZIP; Sandbox 2.8.1 -> 2.8.2 PASS; data format 13 -> 14 check PASS; verify_public_release PASS; public Android feed byte-identical to the verified copy. Evidence: `J:\KharchaBook_Dev\QA\Windows-2.8.2-Candidate`, `J:\KharchaBook_Dev\QA\Android-1.0.18-Candidate`.

## Windows 2.8.2 / Android 1.0.18 verification - 2026-12-02

Android build metadata now says 1.0.18 (118) in `android/package.json`, `android/package-lock.json` and the Gradle defaults, and `BUILD_INSTRUCTIONS.txt` names the current pair. The Android integration test that still expected a phone receipt on a Windows-created entry was aligned with audit H3: that receipt is refused (`not_owner`, nothing stored on Windows), while a receipt added later to the phone's own entry is still held offline across a restart and stored exactly once with identical bytes. Gates: Android full 10 passed / 1 skipped (`zipread.mjs` needs a signed update ZIP) and `run.mjs` 30/30; Windows Python and JS 61 passed, 0 failed, 0 skipped. Not run: signed build, update manifests and publication.

## Windows 2.8.0 released and installed - 2026-12-01 (sequence 60)

Construction Stock and stage costs for Plot registers, data format 13. Full backend, phone sync, Edge, populated Sandbox and public verification passed. The installed app rendered successfully and preserved 78 expenses, original vouchers and 22 referenced file hashes. Three release artifacts are in `Deliverables/2026-12-01`.

## Windows 2.7.31 released - 2026-11-30 (sequence 59)

No Voucher selection verified with 11 rows in one register. Python and sync: 196 passed, 4 skipped. Edge: 4/4. Sandbox upgrade and public verification: PASS. PR #122 merged.

## Windows 2.7.30 released - 2026-11-30 (sequence 58)

**Released and publicly verified:** reviewed accounting suggestions in ordinary expense entry, previously linked parties, exact bank-match hints, Overview payment-source counts and opening-balance guidance. Includes the released 2.7.29 data-safety fixes. Python: 178 run, 4 skipped; sync: 40/40; Edge: 6/6; Sandbox 2.7.29 → 2.7.30: PASS. PR #121 merged.

## Windows 2.7.28 released - 2026-11-29 (sequence 56)

**Released** (`windows-v2.7.28`, Setup SHA-256 `d950322e9822eec8cae30a03e71e39a0db726fb38ce21da980caaafbe5e3925d`): owner controls for software updates. Settings > Software Updates now has a check interval (30 min / hourly / daily, daily default) and an install mode: Ask me (default), opt-in Auto install, or Off. Auto install runs only while no entry/form is open, only after signature + SHA-256 verification, with a verified pre-update backup and rollback. No accounting/data-format change. Gates: Python 159 OK/4 skipped, sync 40/40, Edge e2e 4/4, Sandbox 2.7.27 -> 2.7.28 PASS, public verify PASS sequence 56. PR #120 merged. Auto accounting was reviewed and left unchanged: the existing one-click suggested-head review already implements the safe Option A; no accounting semantics were changed.

## Windows 2.7.27 released - 2026-11-29 (sequence 55)

**Released** (`windows-v2.7.27`, Setup SHA-256 `0c315e7d92eeef997ff46975b4409df17ca567f36e0a3d984627a1773721f76d`): nine proven accounting fixes from the 2026-11-28 deep audit — no more double reversal after journal reversal + archive, no payment counted twice, linked-payment deletion reverses its posting, advances counted once, archived bills not owed, no split payable after contractor link, no register delete with open balances, bank-paid lines in bank reconciliation, payroll follows its register entry. No data-format change and no new feature. Gates: Python 168 OK/4 skipped, sync 40/40, Edge 10/10, Sandbox 2.7.26 -> 2.7.27 PASS, public verification PASS. The first upload carried an old manifest because a background copy overwrote the signed staging files; sequence 54 was therefore burned per the runbook, sequence 55 re-signed, assets replaced, verification re-run PASS. PR #119 merged.

## Windows 2.7.26 released - 2026-11-28 (sequence 53)

**Released** (`windows-v2.7.26`, Setup `aa0d6031…995e`): IMPORTANT data-safety fix - the Payroll and Stock Count screens could not read their own data (HTML-escaped JSON) and saved only the new record, wiping existing employees, entries and items; the server now refuses such a save, and History kept every previous version. Also accounting fixes from an external audit (second bill/invoice edit, archive of unpaid bills/invoices, budget 90%, project report refunds, reversal lines, party links) and about 20 smaller fixes. Gates 50/50 Edge and 312 Python first run; Sandbox upgrade PASS; public feeds verified.

## Android 1.0.17 released - 2026-11-28 (Android sequence 18)

**Released** (`android-v1.0.17`, APK `e7952a0b…cfb`): update from a file reads only the list, its signature and one APK from the ZIP (the ZIP is now 464 MB; memory +175 MB instead of loading it all); changes to an entry ask before being discarded; Android Back answers a question 'no'; quantity 0 is said at once; unused photo files removed; no voucher button for missing entries; OCR timeout frees the picture safely. Found by checking another agent's 17 claims against the real code (its own edits were on an old copy and are not used). Public files verified.

## Windows 2.7.25 released - 2026-11-28 (sequence 52)

**Released** (`windows-v2.7.25`, Setup `50828a75…b838`): fixes from a code review, each checked first. Amount questions ("november total kya hai", "how much did I spend on steel") are exact again in Ask; the update notice also appears while the app is open and never pushes away Undo; voucher chip, blank payroll/stock toasts, first Cash & Bank account as destination, Party Ledger "All types", confirm before removing the backup password, AI subtitle, Ask stops the AI on close, dark warning tag, phone keyboard. Sandbox upgrade PASS; public feeds verified.

## Android 1.0.16 and Windows 2.7.24 released - 2026-11-26 (Android sequence 17, Windows sequence 51)

**Released** after a full audit of the source and the running app (`QA/Full-Audit-2026-11-26/AUDIT_REPORT.md`):
- **Windows 2.7.24** (`windows-v2.7.24`, Setup `eed61501…dba5`): Backup Merge now carries stock, payroll, money received, project estimates and customer estimates (add-only); Tidy up has a Farm head for farm costs; plain message when a bill's payment entry is changed or deleted; 12 more guide topics; the phone feed carries Paid to.
- **Android 1.0.16** (`android-v1.0.16`, APK `6b83517c…faa0`): shows Paid to typed on Windows and finds it in search.
Gates 49/49 Edge first run, phone 30/30 + screens 24/24; Sandbox upgrade PASS; public feeds verified.

## Android 1.0.15 released - 2026-11-26 (Android sequence 16)

**Released** (`android-v1.0.15`, APK `24cf3ee2a11de7c30630b5e82401c67d434ea3173dd685572732648f321d3ca1`): receipt reading on the phone (ML Kit, offline), checked on the real phone; app 47 MB. Public files verified.

## Windows 2.7.23 released - 2026-11-26 (sequence 50)

**Released** (`windows-v2.7.23`, Setup `a6080ec0…7397`): AI checked on real hardware with the owner's Phi-3.5 and the llama.cpp engine: answers in clear English only (other script or repetition falls back to the built-in guide), 3 sentences, no book figures given to the model; a model download brings the engine; the engine closes with the app (job object). Tidy up suggests heads for farm/garden words. Gates 48/48 Edge first run; Sandbox upgrade PASS; public feeds verified.

## Windows 2.7.22 released - 2026-11-26 (sequence 49)

**Released** (`windows-v2.7.22`, Setup `be00ce08…d520`): receipt reading no longer takes a bill number as the largest amount (found on the real phone; Android 1.0.15 already had it). Gates 48/48 Edge first run; Sandbox upgrade PASS; public feeds verified.

## Windows 2.7.21 released - 2026-11-26 (sequence 48)

**Released** (`windows-v2.7.21`, Setup `411a331b…8baf`): AI model manager and accounting guide, grouped Project Tools, stable tests (48/48 Edge first run). Sandbox upgrade PASS; public feeds verified. Android 1.0.15 is built and tested; it is published after a real-phone check.

## Windows 2.7.20 released - 2026-11-26 (sequence 47)

**Released** (`windows-v2.7.20`, Setup `c56b2fd5…2a5e`): updates now download automatically in the background (Settings switch, default on); installing still waits for the owner. All gates passed; Sandbox upgrade PASS; public feeds verified.

## Android 1.0.14 released - 2026-11-26 (Android sequence 15)

**Released** (`android-v1.0.14`, APK `c0a98647b25e60e38f26f5f6e0ac80559bab18b4f1ef6af5f4c7949fe19aaf9c`): smart entry help on the phone, optional Paid to, automatic daily update check. All Android gates passed; public files verified. Windows 2.7.19 unchanged.

## Windows 2.7.19 released - 2026-11-26 (sequence 46)

**Released** (`windows-v2.7.19`, Setup `cabdd500…8932`): people and money (Paid to, project picture, money in and left, monthly reminders), bulk tidy-up actions, report note fix; OpenCode work reviewed, finished and combined. All gates passed; Sandbox upgrade PASS; public feeds verified.

## Windows 2.7.18 released - 2026-11-26 (sequence 45)

**Released** (`windows-v2.7.18`, Setup `d702f48a81165f3dd917c13607028995217b9f8b760c6a47524050695de95cd5`): Entry Preview keeps its descriptive dialog name and the four affected Edge checks were aligned; saved books and accounting are unchanged. Gates: Python 252 OK/4 skipped, sync 39 OK, Edge 38/40 with 2 isolated flakes PASS, JS 2/2, accounting audit 23 PASS/0 FAIL, Sandbox 2.7.17->2.7.18 PASS, public feeds verified. Android 1.0.13 carried byte-for-byte.

## Windows 2.7.17 released - 2026-11-25 (sequence 44)

**Released** (`windows-v2.7.17`, Setup `21a22531…876d`): Smart entry help (AI Phase A) - receipt photo reading, unusual amount note, description understanding, Settings switches. All gates passed; Sandbox upgrade PASS; public feeds verified.

## Windows 2.7.16 + Android 1.0.13 released - 2026-11-25 (sequences 43 / 14)

**Released** (`windows-v2.7.16`, Setup `17b6a642…86a8`, APK `0df61590…85c5`): faster start and screen changes, optional per-entry Note, Add to Shared Bill for a saved entry. One combined release after reviewing OpenCode's two branches. All gates passed; Sandbox upgrade PASS; public feeds verified.

## Windows 2.7.15 released - 2026-11-25 (sequence 42)

**Windows 2.7.15 released** (sequence 42, `windows-v2.7.15`, Setup `5d1d1129…2f49`): Quiet Precision 3.0 slice 2 (B1 headers, B2 KPI pattern, B3 filters, B4 Project File, B5 Needs Attention counts). Gates: Python 201 OK, sync 37 OK, 36 Edge e2e PASS, 42-screen checks clean, Sandbox 2.7.14->2.7.15 PASS. Android 1.0.11 carried.

## Windows 2.7.14 released - 2026-11-25 (sequence 41)

**Windows 2.7.14 released** (sequence 41, `windows-v2.7.14`, Setup `f4caa5df…f963`): Quiet Precision 3.0 slice 1 from the 42-screen audit (docs/QP3). Gates: Python 201 OK, sync 37 OK, 36 Edge e2e PASS, 42-screen automated checks clean, Sandbox 2.7.13->2.7.14 PASS. Android 1.0.11 carried.

## Windows 2.7.13 released — 2026-11-25 (sequence 40)

**Windows 2.7.13 released** (sequence 40, `windows-v2.7.13`, Setup `1615eb65…6f3a`) by Claude from `claude/ux-polish`: expense form essentials-first with optional fold, Paid from beside Payment, grouped accounting tabs, template/category/backup UX fixes (two of these also failed e2e on main), DESIGN_SYSTEM.md (P03 spec). Gates: Python 201 OK/4 skipped, sync 37 OK, 36 Edge e2e PASS (timing waits added for narrow sheets), perf 5k p50 register 74 ms/P&L 206 ms/cold start 2.6 s, secret scan clean, Sandbox 2.7.12->2.7.13 PASS. Android 1.0.11 carried byte-for-byte.

## Android 1.0.11 released — 2026-11-25 (Android sequence 12)

**Android 1.0.11 released** (code 111, Android feed sequence 12, `android-v1.0.11`, latest) by Claude from `claude/android-1.0.11` (PR #94 merged in): receipt viewer UX-06a/b (new selection clears the old preview; per-sheet download state, no false 'already downloading'). APK SHA-256 `dc73bef2279d3fe431394d7476a7b684e04994d13bb71c57ef9a5e410c11a99e`, certificate `85779dc7…25bb` unchanged. Gates: android test/run.mjs 26/26 PASS with Windows 2.7.12; release_tool verify OK seq 12; staged.mjs PASS with the built-in key (tampered list refused); live ZIP re-verified. Windows 2.7.12 (seq 39) carried byte-for-byte; verify_public_release PASS after publish. Build used a portable Temurin JDK 21 at J:/KharchaBook_Dev/tools/jdk21 (Android Studio JBR is broken). Owner phone check pending: J:/KharchaBook_Dev/PHONE_CHECKLIST.txt.

## Windows 2.7.12 released — 2026-11-25 (sequence 39)

**Windows 2.7.12 released** (sequence 39, `windows-v2.7.12`, Setup `01914afe…486f27`) by Claude from `claude/accounting-audit-fixes`: accounting audit fixes (stock/payroll data loss, advance double count, Cash/Bank balance = trial balance, opening balance as equity, aging review totals, P&L refunds), payroll to register (owner decision), Codex P02 Windows UX fixes (UX-03/04/05/07/08/09, O-01), trial balance 480px overflow, PR #74 + PR #93 merged in. Gates: Python 201 OK/4 skipped, sync 37 OK, 17 Edge e2e PASS, audit scripts 23/23 PASS, Sandbox 2.7.11->2.7.12 PASS, verify_public_release PASS (signature, seq 39, 2.7.11 offered 2.7.12, Android files present). Android UX-06a/b is a separate untested draft PR #94; Android 1.0.10 files carried byte-for-byte. Feature freeze: docs/FEATURE_FREEZE.md.

## Issue #79 ΓÇö read-only Mera Hisaab, Udhaar, Party Ledger, Project Summary ΓÇö 2026-11-22 (development-complete, UNRELEASED)

Four Windows-derived read-only screens implemented on branch `opencode/android-readonly-insights`:
Home tiles, provenance/`Last synced`, stale/offline cached figures, period filters, supplier search
and voucher/type filters. One additive sealed `insights_snapshot` route on the existing paired
`/api/sync` channel (Windows branch `opencode/windows-readonly-insights` commit `7eb1b29`, pushed).
No phone-side accounting, posting, settle/edit/delete, schema change, signing, release or live-data
change; PR #74 untouched. Disposable-data gates: Windows focused **4/4**, full Python **233 OK / 4 skipped**,
Android integration **26/26** (adds old-Windows `unknown_route` backward-compat regression), headless-Edge UI **20/20**, `node --check`/`npm run bundle` OK.
Unsigned `assembleDebug` compile check **BUILD SUCCESSFUL** (JDK 21/SDK 36, APK SHA-256
`AF498AF7A7B7B117B88CE34AC83E3476CFE6D4CF4DCEFF0F1B51726A1CF46103`) ΓÇö never installed/signed/released.
18 working light/dark screenshots in `docs/evidence/issue-79/`. Details/limits:
`docs/ANDROID_READONLY_INSIGHTS_EVIDENCE.md`. Physical-device run for these new screens, production
pairing/sync and accountant review of real books remain pending; released APK unchanged.

## Android 1.0.9 source audit ΓÇö 2026-11-22 (tested, unreleased)

OpenCode now owns Android development. Isolated branch `opencode/android-1.0.9-audit` from `15a190d`: audited the real Capacitor/JDK21/SDK36 source, aligned metadata to shipped 1.0.9/109, added protocol/row-field drift guard, a 200-entry push regression, and fixed unbounded voucher assignment (`too_many` at 201 ops) with `PUSH_BATCH=40`. Disposable PC logic suite against `J:/kb-unpaid-receipt/windows`: **ALL 24 PASSED** (baseline 21), including `201-voucher assignment + refresh 376 ms`. Extra disposable suites: signed-update verifier **7/7**, relay adapters **3/3**, headless-Edge screen suite **19/19** plus photo-first **3/3** (browser substitutes, not native/device evidence). `npm ci`, `npm run sync`, `node --check`, and unsigned `assembleDebug` **BUILD SUCCESSFUL** (`com.kharchabook.lite` 109/1.0.9, SDK 36, APK SHA-256 `004170d5...dc2726ea`). Physical Vivo V2427 checked read-only on ADB 5038: installed 1.0.9/109 hash `f287564a...562067` matches published release; no pairing/sync/data change. No emulator, signing key, publish or release. Details and blockers: `docs/ANDROID_1_0_9_AUDIT.md`, matrix: `docs/ANDROID_FEATURE_MATRIX.md`.

## Stable shared feed ΓÇö Android 1.0.9 and Windows 2.6.13

The owner reported the Vivo post-update checks were okay after manually installing the exact 1.0.9 build 109 APK. The already issued Android sequence 10 was promoted to the [shared GitHub Latest release](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/android-v1.0.9) alongside the exact Windows 2.6.13 sequence-25 assets. Older versioned releases and manual downloads remain available.

Anonymous checks through the existing repository address used both applications' update verifiers. Android 1.0.8 selected 1.0.9 and downloaded the matching signed APK. Android 1.0.9 reported up to date. Windows 2.6.12 selected 2.6.13 and downloaded the matching Setup. Windows 2.6.13 reported up to date. Neither payload nor signed manifest changed during promotion. Evidence is on J: under Android-Live-109-Verif/public-testing.

## Android 1.0.9 manual testing release ΓÇö 2026-11-16

Published [Android 1.0.9 testing](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/android-v1.0.9), build 109 and signed sequence 10. The APK, compact signed ZIP, manifest and detached signature were downloaded anonymously and matched their exact SHA-256 hashes. The compact ZIP carries the exact issued manifest, signature and build 109 APK. The full historical ZIP stays in local staging. Windows 2.6.13 remains Latest with the unchanged public Android 1.0.8 OTA feed.

The owner's Vivo had the exact published build-108 APK and the matching release signing certificate. The owner reported pairing and zero pending entries. The exact compact ZIP was copied to Downloads and its hash verified on the device. The owner installed the update manually. The installed production APK was independently verified as build 109 with the same SHA-256 as the release. The owner is checking accounting data, receipts and pairing after the update. Those preservation checks are pending. Existing native isolated-app results stand.

## Vivo native edit and file picker ΓÇö 2026-11-16

The isolated Vivo test package, build 109, ran against packaged Windows 2.6.13 and a disposable J: register. Android hardware Back closed Entry Preview. Windows-origin Edit was absent with permission disabled. Enabling the paired test device's register-edit permission exposed Edit. Saving an authorized amount change from Rs 5,000 to Rs 5,123 posted once, kept the ledger at two entries and changed the total from Rs 15,125 to Rs 15,248. The edit preserved the registered entry ID, original voucher V1, creation timestamp, expense date, receipt association and SHA-256. Windows recorded a phone-origin audit event. Register-edit permission was disabled again after the check.

Android DocumentsUI selected a 181-byte synthetic PNG. The Windows download matched SHA-256 `52ad83ecb9fff7c9585ac05b65da90cdc78318510e5328500afa47946e2da63b`. The existing receipt remained attached, and the picker did not alter entries or totals. Follow-up receipt and independent document preview did not complete before wireless debugging disconnected.

The owner confirmed the Vivo is the only available phone. These results use the isolated test application ID. The exact production-identity 1.0.8 to 1.0.9 signed upgrade remains unverified. Android 1.0.9 build 109 sequence 10 stays staged. The public Android feed continues to serve 1.0.8.

## Android signed 1.0.9 ΓÇö physical upgrade pending

The exact signed release is staged privately at `J:/KharchaBook_Archive/Disposable_Test_Work/Android-Quiet-Precision-Integration/next-unsigned-9d570d0/signed-seq10`. Android 1.0.9 build 109 and signed-update sequence 10 are already issued. APK SHA-256 `f287564afaeb0fc7679a5e76ec0bbc0cab4fa5ac35e66519d80d55b533562067`. The 1.0.8 and 1.0.9 package certificates match. Signed manifest, ZIP, exact APK bytes and tampering rejection passed with the existing app verifier.

The separate Vivo test package already passed QR, Photo first, keyboard, offline process restart, debug in-place upgrade, pairing preservation, exact receipt bytes and repeated Wi-Fi sync. The real release-identity 1.0.8 ΓåÆ 1.0.9 in-place check is still pending on the separate test phone. Its synthetic Windows fixture, sample receipt and local signed test ZIP are ready on J:. Keep the current Android feed at the verified public 1.0.8 build 108 sequence 9 until Android acceptance. Windows 2.6.13 sequence 25 is independently public and verified.

# KharchaBook development progress

## Vivo native Photo first and Windows sync ΓÇö 2026-11-16

**Physical Vivo V2427, disposable package:** The owner scanned a native QR and opened Vivo Review Plot. With the Windows test server stopped, Photo first opened the camera, the keyboard worked, and the owner saved a Rs 125 expense with the original photo. The Android SQLite snapshot confirmed one pending expense and one pending receipt while the confirmed register remained at Rs 15,000 and one entry.

**In-place debug build 108 ΓåÆ 109:** Both APKs use the isolated test application ID and the same debug signing certificate. SQLite and original receipt checks matched before restart, after force-stop/reopen, and after installing build 109 over build 108 while the Windows test server stayed offline. The entry and operation IDs, V2, creation timestamp, pairing fingerprint and 3,960,554-byte receipt were preserved.

**Direct Wi-Fi sync:** Restarting the packaged disposable Windows server and reopening the test app synced without re-pairing. Android marked the entry and receipt synced. Windows had two transactions, Rs 5,125 in expenses and Rs 15,125 including the opening balance. The original Windows V1 entry and its timestamp were unchanged. V2 retained its ID and creation timestamp. The one associated receipt downloaded through the Windows attachment endpoint matched the phone's original SHA-256: `66be0d55a591a008c722b47a4815a9e1b037415ca70bc30661be2702fc1a7f53`.

Native screenshots and snapshots are retained locally in the disposable fixture. After reconnecting wireless debugging, a second launch on the same physical Vivo authenticated to the packaged Windows server. The repeat sync left the Windows register at two entries, Rs 5,125 in expenses and Rs 15,125 total. The synced expense retained V2 and its creation timestamp, with exactly one receipt whose downloaded SHA-256 still matched. Production-signed installation, native file picker, hardware Back, Windows-origin historical editing on-device and the 10ΓÇô15 second entry target remain unverified.

The unsigned Android 1.0.9 build 109 candidate is staged under the Android integration test root at `next-unsigned-9d570d0`. The APK metadata reports the regular application ID, and all seven packaged web assets matched both the previously reviewed unsigned preview and the debug app run on Vivo. SHA-256 `3945ac94238434f99c75f11d9469d0dbfd2f3027c48928a79fc497a5039d1cc0`. The build version is provisional until the authorized issuance check. No signing sequence was issued.

A focused privacy inspection inventoried all 1,108 entries in the exact unsigned build-109 APK and checked assets and DEX for known private fixtures and signing material. The local 1.0.8 build-108 sequence-9 baseline manifest signature and exact APK SHA-256 verified against the app trust key. Final signed APK verification, authorized issuance records and an isolated same-package signed upgrade remain pending.

## Android Quiet Precision integration ΓÇö 2026-11-15

The Android integration branch combines the draft Home, Register, Add/Edit, Detail and Settings layouts with amount sorting, exact amount/date/voucher search and Recently Added. A Home or Settings Add action asks which register to use when multiple registers exist. Description and amount are at the top of Add/Edit, with Save and Cancel always reachable in the browser at the checked phone dimensions. Register actions, supporting documents, receipt capture/picker, QR/PIN, Settings and signed-update controls still use the existing flows. Recently Added reads recorded timestamps without writing to the ledger.

The combined browser run passed 20 checks against a disposable Windows server. It covered pairing status and QR/PIN with browser substitutes, navigation and register selection/cancel, sort and exact search with unchanged ledger snapshots, rate calculation, multi-line vouchers, receipt attachment, offline entry/edit, and Save/Cancel. [Matching light/dark before-and-after evidence](docs/ux-evidence/android-quiet-precision-integration/README.md). Physical Android camera, keyboard, file picker, hardware Back, historical Windows-entry editing and in-place APK upgrade remain pending.

The private [integration PR #9](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/9) remains a draft. Android SDK 36 and JDK 21 produced an unsigned APK from the app source in commit `63830c8559b4cf807abf59c98e23741299fe76d3`. Package `com.kharchabook.lite`, build 108/version 1.0.8 were verified as preview metadata only. Packaged web assets match the reviewed files. APK SHA-256 `c747c2f192c5564ab5a6039550cfa7bca0f3f0b9e4659442b76e15f9929ee88a`. ADB listed no connected devices. The published Android APK and sequence 9 remain unchanged.

Photo first now uses the register visit that opened the camera. A capture returning after navigation cannot open an expense draft on a later visit. The focused browser run passed three checks, including QR pairing with the browser substitute and the full Photo first action. With the Windows route unavailable, the phone UI showed one pending expense and the Windows ledger stayed unchanged. On reconnect, the exact captured SHA-256 reached one Windows entry, with one receipt after repeat sync. The rebuilt unsigned APK includes the correction from `49ec4cd` and matches the reviewed bundle. Its SHA-256 is `29dcdc5937cc502c02ac76765db9dd31e9149f61eec461fc88cf09208ac3f712`. The earlier preview is archived by hash. Physical capture, SQLite persistence on the phone and signed APK installation remain unverified for the combined source.

Wi-Fi rediscovery reproduced a timeout on the reachable computer in the disposable Android/Windows integration test. The phone now reserves and persists counters in one write before scanning for the computer, while the normal handshake still uses the existing request path. The focused address-change and restart run passed 2/2. The rate-basis, older-PC and permission/conflict run passed 3/3. The intermediate broad run passed through offline restart, interrupted retries, receipt-byte integrity, restore review, revocation and large-register sync before a handshake interception assertion exposed the need to retain the normal request path. All these runs used Node SQLite and a simulated network.

On Vivo V2427, ADB installed `com.kharchabook.lite.pairingtest` and verified the installed APK hash `729064e3b12fbde07d38388f781450ec15f9f3e4fd1fa4ba3ad75add75883e02`. This debug build includes the Photo first fix. The phone went to sleep before native pairing completed. The idle test listener was stopped, preserving the disposable `Vivo Review Plot` fixture on J:. On-device QR, camera, keyboard, restart and signed in-place update are still open.

Gradle rebuilt the unsigned APK from the reviewed rediscovery source at `148a53a`. The bundled CSS, HTML and JavaScript match the staged output. SHA-256 `d52a0c372174d331605d848452f504691a7f50eb1c8df84ffe2383d7edf69614`. The prior unsigned preview is archived separately. The signed public Android release remains 1.0.8 build 108.

## Windows native backup folder picker acceptance

Gate C passed in the packaged Windows 2.6.8 app using its actual native dialog and a disposable database. Folder A saved and persisted, Cancel left Folder A unchanged, and Folder B saved and persisted. The parity matrix now records 127 direct passes, 2 equivalent controls, 0 failures and 480 not individually verified. All four Windows release-critical gates pass. Windows-only GO for release-candidate preparation. [Picker evidence and screenshot hashes](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#actual-windows-folder-picker-acceptance).

Actual 125% Windows display scaling passed for Dashboard, Register, Add/Edit Expense, Backup Settings and the native folder picker. Save and Cancel were visible and unobstructed, and the synthetic ledger stayed identical. Actual 150% and native Android verification remain open. [125% evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#actual-windows-125-display-scaling).

The packaged Project Tools delete confirmation and Recently Deleted register restore passed on synthetic data. Close and Cancel made no delete request. Confirm and Restore preserved both entries, the balance, original IDs, vouchers, timestamps and both attachment hashes. Latest parity counts are 130 PASS, 2 equivalent, 0 FAIL and 477 not individually verified. [Register recovery evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#project-tools-register-deletion-and-recovery).

## Android register search

Standalone search amounts match the amount field exactly. Formatted amounts such as `Rs. 25,000.00` work inside searches with comma or pipe alternatives. Search accepts expense dates in ISO and day/month/year formats and exact voucher queries such as `voucher:V90`.

The Android bundle and the initial **17/17 disposable browser checks** passed on top of the amount sorting draft. The search test covered numeric false positives in descriptions, nearby amounts, formatted alternatives, exact vouchers, dates, sorting, creation-date filtering and an unchanged Windows ledger snapshot. Native Android and actual Windows 150% scaling remain unverified.

Search navigation follow-up: the new regression test reproduced a null focus error after leaving a register with a search refresh pending. Delayed refreshes are now scoped to their register, and focus restoration checks the current screen. The search draft passed **18/18** browser checks. The combined Quiet Precision, amount sorting, Recently Added and search candidate passed **20/20** with synthetic data. Native Android interaction is still tracked separately.

The Android UI also passed **19/19 browser checks** in a disposable integration of the Quiet Precision (`933c8ef`), Amount Sorting (`4357dcc`), Recently Added (`96509ca`) and Search (`8754306`) draft code. The run included Home navigation, offline edit, unknown creation timestamps, exact search with sorting and date filters, and an unchanged ledger snapshot after searching. Browser substitutes handled native Android plugins. The draft PRs remain separate.


## Quiet Precision Android register refinement ΓÇö 2026-11-15

Grouped the always-visible **Sort by** and **Entry creation date** controls into a compact register toolbar. Labels and selectors align in two clear rows, reducing vertical clutter while keeping every choice immediately visible. Search, sorting and date-filter handlers are unchanged. Rebuilt the local Android web bundle from source; no APK was built.

Verification: `npm ci` from the locked Android dependencies, `npm run bundle`, JavaScript syntax checks, and the focused browser screen suite **16/16 passed**. At 360, 392 and 412 px widths, both controls stayed visible with no horizontal overflow. On synthetic entries, Recently Added First + Last 7 Days showed all three rows; clearing the filter restored the same rows and Rs 352,500 filtered ledger total. Browser plugin substitutes were used; native Android display and interactions remain unverified.

Synthetic before/after screen captures: [before](docs/ux-evidence/quiet-precision/android-register-before.png) ┬╖ [after](docs/ux-evidence/quiet-precision/android-register-after.png). No accounting, database, sync, voucher, receipt, or update logic changed. Windows Gate C and actual Windows DPI remain deferred and unverified. PR #2 remains draft.

## Windows-origin expense editing ΓÇö Windows 2.6.7 / Android 1.0.8 (108)

Implemented and tested against disposable data. In Windows Settings ΓåÆ Phone Access, choose **Allow register edits** for the specific paired phone and sync the phone once. Android can then queue edits for confirmed register entries offline. Windows still checks permissions, the backup epoch and the ledger revision before posting. The confirmed total stays in place while an edit is pending. Older servers leave the edit queued. Windows-origin edits use direct sync.

Focused checks cover permissions, old-server behavior, offline restart, Windows conflict, backup-epoch mismatch, retries, phone-origin edits, original vouchers and timestamps, receipt hashes and KB-22 amounts.



## Published baseline
Windows 2.6.6 sequence 17 stable and Android 1.0.7 sequence 8 testing prerelease are on the public binary release repository. Physical Android upgrade verification remains outstanding. See the previous KB22 development note for earlier test commands and the KB01ΓÇôKB21 audit for historical evidence.


## Released Windows 2.6.7 and Android 1.0.8
Windows stable sequence 18 and Android testing prerelease build 108 sequence 9 are published in KHARCHABOOK-LITE-UPDATES. The populated Windows 2.6.4 signed Settings upgrade passed. Packaged Windows single-device authorization and disposable Android client offline, conflict, and direct-sync tests passed. Android release certificate continuity and signed ZIP verification passed. No disposable Android device was attached, so signed APK in-place preservation and on-device Edit UI remain pending.
Anonymous Windows signed feed discovery and installer digest verified. Android APK and ZIP public downloads verified. Windows full offline ZIP remains local because its historical setup binaries contain private examples. No live installs.

Windows startup fix (development): Start with Windows now recognizes Setup-registered custom install paths. Four focused checks passed. Packaged upgrade and Windows sign-in verification pending.

Windows 2.6.8 (signed sequence 19): custom install startup verified in Windows Sandbox. Signed 2.6.7 upgrade preserved the disposable database and attachment hashes. Enabled Start with Windows from General and verified tray launch with --tray. Android remains 1.0.8.

Hosted Android checks: the existing Android 1.0.8 saved repository URL uses /releases/latest/download. Keep the exact Android signed manifest, signature and advertised APK on every new latest Windows release of the shared public updates repository. Verified the public downloads and Android trusted signature, code selection and APK SHA-256. Device install was not performed.

## Quiet Precision development acceptance
The UX branch includes current development history. The attached prototype and PR design specification guided platform CSS changes. Figma was rate-limited. The source inventory captured 1,208 template and handler references before changes. The count is not a functional pass count.
Unsigned packaged Windows Edge checks passed 18 targeted assertions at 1280├ù720, 1366├ù768 and 1440├ù900 across light and dark themes. Overview, exact amount search, register, entry preview, edit form, reachable Save, Cancel and General settings were exercised. Original ledger rows and totals matched. Packaged project suite passed supplier, filters, overall budget, contractor, receipt review, document list and milestone workflows.
Android shares the revised surfaces and Inter font, with source-level browser checks using simulated Android plugins. Full control-by-control acceptance, Windows scaling, native Android keyboard and device workflows remain open. Never ship this as fully verified. No production install or signing.
[Parity matrix](UI_FEATURE_PARITY_MATRIX.md) ┬╖ [before and after evidence](windows/docs/quiet-precision-evidence)

Acceptance evidence: packaged Windows project and schedule suites both passed, including supplier, contractor advances, budget, receipt review, document listing, milestone, photo and correction history flows. The Android browser suite passed 15/15 at 360├ù760 with simulated native plugins. Stale status assertions were aligned with current text and the denied-edit case now targets a Windows-origin entry.

## Quiet Precision remaining parity acceptance
Baseline: Windows source 2.6.8 (issued stable sequence 19), Android 1.0.8. No application code changes in this acceptance checkpoint.
The static matrix consolidates repeated markup into template controls and retains the old source occurrences for traceability. Runtime-generated choices and all permission/validation branches are still incomplete. See the matrix for explicit evidence rather than inferring a pass from unchanged markup.
Packaged Windows: all eight Settings tabs navigated; Back Up Now and Verify passed; Merge and confirmation-gated Replace preserved disposable register/entry IDs, vouchers, timestamps, total and receipt/supporting-document SHA-256. The separate filtered export test exercised Excel and PDF save, then opened both files independently and verified the in-period Rs 144,900 entry and exclusion of out-of-period entries.
Packaged Windows Edge layout checks at 125% and 150% emulation passed on a 19-entry fixture with long text, large amounts, focus and reduced motion. The narrow register uses its existing compact entry action. Actual Windows display scaling remains unverified.
Source-backed Edge checks passed Bill Book PDF, Project File file upload/reuse/linking/removal and handover, authenticated LAN upload/view, import and bulk delete with History undo, and numeric validation. Prior packaged project and schedule passes reused. No application regression demonstrated. A zoom test locator initially targeted the hidden desktop table below the existing responsive breakpoint; corrected the check to target the visible entry action.
Android browser evidence remains 15/15 from prior acceptance. No disposable Android phone was available. Native keyboard, picker, camera, QR, installation, back navigation and on-device edit confirmation remain unverified. Advanced Settings actions, manual transfer UI, all export variants, shortcut coverage and all remaining matrix items are pending. PR stays draft.

- Quiet Precision draft: 14 additional risk-based workflows passed. [Evidence and remaining gates](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md).

## Release-critical follow-up
Five additional redesigned packaged Windows workflows passed: (1) manual encrypted transfer, password validation, cancelled unlock, correct unlock, Merge and Undo; (2) report logo upload, reload persistence and removal; (3) category rename cancellation/save and reorder; (4) receipt viewer invalid replacement rejection, successful replacement, cancelled removal and confirmed removal; (5) slash, Q, V, N and Escape with an unsaved draft restored on reopen and no posted transaction. Scripts: e2e_quiet_precision_critical.cjs and e2e_quiet_precision_critical_follow.cjs. IDs, vouchers, amounts, creation timestamps and totals were unchanged where checked. Prior attachment hash and API recovery results remain the evidence for byte integrity and recovery; viewer removal recovery was not exercised through the UI.
Windows NO-GO remains: redesigned device grant/revoke and denied UI after revocation, signed feed save/check/download/ready cancellation, backup destination and password settings, and receipt recovery through Recently Deleted still need direct UI evidence. Native Windows scaling and native Android checks remain separate unverified gates. No application code, live data or published releases changed.


## Quiet Precision final Windows gates ΓÇö 2026-11-15

Packaged PR #2 disposable acceptance: Phone Access grant/revoke and denied edit **PASS** using an encrypted simulated paired client; signed update feed save/check/download/ready/cancel, invalid feed, and current-version response **PASS**; receipt removal and Recently Deleted restoration with attachment SHA-256 and ledger identity checks **PASS**. Backup destination persistence/validation and encrypted backup/password/restore checks passed inside the app, but actual native Windows folder picker selection/cancel remains **UNVERIFIED**, so Gate C is not closed. Windows-only recommendation remains **NO-GO pending that native dialog check**.

Matrix updated: 609 unique static controls, 126 PASS, 2 covered by equivalent, 0 confirmed FAIL, 481 NOT TESTED. Do not interpret the 17 added control rows or these four workflow results as full parity. Android native/device checks and actual Windows DPI checks remain unverified. Evidence and limitations: [Quiet Precision risk acceptance](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md). No application behavior changed; PR remains draft.

## Native Windows acceptance follow-up ΓÇö 2026-11-15

Gate C remains UNVERIFIED. Desktop access failed at initialization with OS error 3 before the native folder dialog could be exercised. Actual 125% and 150% scaling were also unverified. Windows-only NO-GO remains pending the picker check. See [risk acceptance evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md). Matrix counts are unchanged.

## Desktop access diagnosis ΓÇö 2026-11-15

Targeted recovery confirmed the desktop runtime still fails before plain JavaScript execution after a kernel reset. The exact missing internal path remains unknown. Active Windows console session and installed Node were verified. The packaged disposable Windows 2.6.8 app independently started and passed its health check, then its isolated process was closed. Native picker and actual 125%/150% DPI remain UNVERIFIED. No application defect was demonstrated. Windows-only NO-GO and all matrix counts remain unchanged. Detailed environment and package evidence is in windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md.

## Android register amount sorting

Added **Amount (highest first)** to the Android register Sort by control. Existing Expense Date and Recently Added First options remain, and sorting composes with the existing text/exact-amount search and Today/Yesterday/Last 7 Days entry-creation filters. Equal amounts keep newer known entry-creation times first. This changes presentation order only.

Focused UI test added to `android/test/screens.mjs` using the existing synthetic Plot fixture. JavaScript syntax checks passed. After `npm ci` using the existing lockfile, the focused browser screen test passed 15/15. It verified descending amount sort, combined exact/text search, the Last 7 Days filter, and identical ledger IDs, vouchers, creation timestamps, amounts and signed totals before/after sorting. Native Android interaction remains unverified. The updated UX base was then merged into PR #3 without rewriting history; the combined screen suite passed 16/16, including descending Amount sorting, composed search/date filters, responsive controls, and unchanged ledger identities/totals.

===== UPDATED AUDIT BASE HISTORY PRESERVED =====
## Android 1.0.9 source audit ╬ô├ç├╢ 2026-11-22 (tested, unreleased)

OpenCode now owns Android development. Isolated branch `opencode/android-1.0.9-audit` from `15a190d`: audited the real Capacitor/JDK21/SDK36 source, aligned metadata to shipped 1.0.9/109, added protocol/row-field drift guard, a 200-entry push regression, and fixed unbounded voucher assignment (`too_many` at 201 ops) with `PUSH_BATCH=40`. Disposable PC logic suite against `J:/kb-unpaid-receipt/windows`: **ALL 24 PASSED** (baseline 21), including `201-voucher assignment + refresh 376 ms`. Extra disposable suites: signed-update verifier **7/7**, relay adapters **3/3**, headless-Edge screen suite **19/19** plus photo-first **3/3** (browser substitutes, not native/device evidence). `npm ci`, `npm run sync`, `node --check`, and unsigned `assembleDebug` **BUILD SUCCESSFUL** (`com.kharchabook.lite` 109/1.0.9, SDK 36, APK SHA-256 `004170d5...dc2726ea`). Physical Vivo V2427 checked read-only on ADB 5038: installed 1.0.9/109 hash `f287564a...562067` matches published release; no pairing/sync/data change. No emulator, signing key, publish or release. Details and blockers: `docs/ANDROID_1_0_9_AUDIT.md`, matrix: `docs/ANDROID_FEATURE_MATRIX.md`.

## Stable shared feed ╬ô├ç├╢ Android 1.0.9 and Windows 2.6.13

The owner reported the Vivo post-update checks were okay after manually installing the exact 1.0.9 build 109 APK. The already issued Android sequence 10 was promoted to the [shared GitHub Latest release](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/android-v1.0.9) alongside the exact Windows 2.6.13 sequence-25 assets. Older versioned releases and manual downloads remain available.

Anonymous checks through the existing repository address used both applications' update verifiers. Android 1.0.8 selected 1.0.9 and downloaded the matching signed APK. Android 1.0.9 reported up to date. Windows 2.6.12 selected 2.6.13 and downloaded the matching Setup. Windows 2.6.13 reported up to date. Neither payload nor signed manifest changed during promotion. Evidence is on J: under Android-Live-109-Verif/public-testing.

## Android 1.0.9 manual testing release ╬ô├ç├╢ 2026-11-16

Published [Android 1.0.9 testing](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/android-v1.0.9), build 109 and signed sequence 10. The APK, compact signed ZIP, manifest and detached signature were downloaded anonymously and matched their exact SHA-256 hashes. The compact ZIP carries the exact issued manifest, signature and build 109 APK. The full historical ZIP stays in local staging. Windows 2.6.13 remains Latest with the unchanged public Android 1.0.8 OTA feed.

The owner's Vivo had the exact published build-108 APK and the matching release signing certificate. The owner reported pairing and zero pending entries. The exact compact ZIP was copied to Downloads and its hash verified on the device. The owner installed the update manually. The installed production APK was independently verified as build 109 with the same SHA-256 as the release. The owner is checking accounting data, receipts and pairing after the update. Those preservation checks are pending. Existing native isolated-app results stand.

## Vivo native edit and file picker ╬ô├ç├╢ 2026-11-16

The isolated Vivo test package, build 109, ran against packaged Windows 2.6.13 and a disposable J: register. Android hardware Back closed Entry Preview. Windows-origin Edit was absent with permission disabled. Enabling the paired test device's register-edit permission exposed Edit. Saving an authorized amount change from Rs 5,000 to Rs 5,123 posted once, kept the ledger at two entries and changed the total from Rs 15,125 to Rs 15,248. The edit preserved the registered entry ID, original voucher V1, creation timestamp, expense date, receipt association and SHA-256. Windows recorded a phone-origin audit event. Register-edit permission was disabled again after the check.

Android DocumentsUI selected a 181-byte synthetic PNG. The Windows download matched SHA-256 `52ad83ecb9fff7c9585ac05b65da90cdc78318510e5328500afa47946e2da63b`. The existing receipt remained attached, and the picker did not alter entries or totals. Follow-up receipt and independent document preview did not complete before wireless debugging disconnected.

The owner confirmed the Vivo is the only available phone. These results use the isolated test application ID. The exact production-identity 1.0.8 to 1.0.9 signed upgrade remains unverified. Android 1.0.9 build 109 sequence 10 stays staged. The public Android feed continues to serve 1.0.8.

## Android signed 1.0.9 ╬ô├ç├╢ physical upgrade pending

The exact signed release is staged privately at `J:/KharchaBook_Archive/Disposable_Test_Work/Android-Quiet-Precision-Integration/next-unsigned-9d570d0/signed-seq10`. Android 1.0.9 build 109 and signed-update sequence 10 are already issued. APK SHA-256 `f287564afaeb0fc7679a5e76ec0bbc0cab4fa5ac35e66519d80d55b533562067`. The 1.0.8 and 1.0.9 package certificates match. Signed manifest, ZIP, exact APK bytes and tampering rejection passed with the existing app verifier.

The separate Vivo test package already passed QR, Photo first, keyboard, offline process restart, debug in-place upgrade, pairing preservation, exact receipt bytes and repeated Wi-Fi sync. The real release-identity 1.0.8 ╬ô├Ñ├å 1.0.9 in-place check is still pending on the separate test phone. Its synthetic Windows fixture, sample receipt and local signed test ZIP are ready on J:. Keep the current Android feed at the verified public 1.0.8 build 108 sequence 9 until Android acceptance. Windows 2.6.13 sequence 25 is independently public and verified.

# KharchaBook development progress

## Vivo native Photo first and Windows sync ╬ô├ç├╢ 2026-11-16

**Physical Vivo V2427, disposable package:** The owner scanned a native QR and opened Vivo Review Plot. With the Windows test server stopped, Photo first opened the camera, the keyboard worked, and the owner saved a Rs 125 expense with the original photo. The Android SQLite snapshot confirmed one pending expense and one pending receipt while the confirmed register remained at Rs 15,000 and one entry.

**In-place debug build 108 ╬ô├Ñ├å 109:** Both APKs use the isolated test application ID and the same debug signing certificate. SQLite and original receipt checks matched before restart, after force-stop/reopen, and after installing build 109 over build 108 while the Windows test server stayed offline. The entry and operation IDs, V2, creation timestamp, pairing fingerprint and 3,960,554-byte receipt were preserved.

**Direct Wi-Fi sync:** Restarting the packaged disposable Windows server and reopening the test app synced without re-pairing. Android marked the entry and receipt synced. Windows had two transactions, Rs 5,125 in expenses and Rs 15,125 including the opening balance. The original Windows V1 entry and its timestamp were unchanged. V2 retained its ID and creation timestamp. The one associated receipt downloaded through the Windows attachment endpoint matched the phone's original SHA-256: `66be0d55a591a008c722b47a4815a9e1b037415ca70bc30661be2702fc1a7f53`.

Native screenshots and snapshots are retained locally in the disposable fixture. After reconnecting wireless debugging, a second launch on the same physical Vivo authenticated to the packaged Windows server. The repeat sync left the Windows register at two entries, Rs 5,125 in expenses and Rs 15,125 total. The synced expense retained V2 and its creation timestamp, with exactly one receipt whose downloaded SHA-256 still matched. Production-signed installation, native file picker, hardware Back, Windows-origin historical editing on-device and the 10╬ô├ç├┤15 second entry target remain unverified.

The unsigned Android 1.0.9 build 109 candidate is staged under the Android integration test root at `next-unsigned-9d570d0`. The APK metadata reports the regular application ID, and all seven packaged web assets matched both the previously reviewed unsigned preview and the debug app run on Vivo. SHA-256 `3945ac94238434f99c75f11d9469d0dbfd2f3027c48928a79fc497a5039d1cc0`. The build version is provisional until the authorized issuance check. No signing sequence was issued.

A focused privacy inspection inventoried all 1,108 entries in the exact unsigned build-109 APK and checked assets and DEX for known private fixtures and signing material. The local 1.0.8 build-108 sequence-9 baseline manifest signature and exact APK SHA-256 verified against the app trust key. Final signed APK verification, authorized issuance records and an isolated same-package signed upgrade remain pending.

## Android Quiet Precision integration ╬ô├ç├╢ 2026-11-15

The Android integration branch combines the draft Home, Register, Add/Edit, Detail and Settings layouts with amount sorting, exact amount/date/voucher search and Recently Added. A Home or Settings Add action asks which register to use when multiple registers exist. Description and amount are at the top of Add/Edit, with Save and Cancel always reachable in the browser at the checked phone dimensions. Register actions, supporting documents, receipt capture/picker, QR/PIN, Settings and signed-update controls still use the existing flows. Recently Added reads recorded timestamps without writing to the ledger.

The combined browser run passed 20 checks against a disposable Windows server. It covered pairing status and QR/PIN with browser substitutes, navigation and register selection/cancel, sort and exact search with unchanged ledger snapshots, rate calculation, multi-line vouchers, receipt attachment, offline entry/edit, and Save/Cancel. [Matching light/dark before-and-after evidence](docs/ux-evidence/android-quiet-precision-integration/README.md). Physical Android camera, keyboard, file picker, hardware Back, historical Windows-entry editing and in-place APK upgrade remain pending.

The private [integration PR #9](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/9) remains a draft. Android SDK 36 and JDK 21 produced an unsigned APK from the app source in commit `63830c8559b4cf807abf59c98e23741299fe76d3`. Package `com.kharchabook.lite`, build 108/version 1.0.8 were verified as preview metadata only. Packaged web assets match the reviewed files. APK SHA-256 `c747c2f192c5564ab5a6039550cfa7bca0f3f0b9e4659442b76e15f9929ee88a`. ADB listed no connected devices. The published Android APK and sequence 9 remain unchanged.

Photo first now uses the register visit that opened the camera. A capture returning after navigation cannot open an expense draft on a later visit. The focused browser run passed three checks, including QR pairing with the browser substitute and the full Photo first action. With the Windows route unavailable, the phone UI showed one pending expense and the Windows ledger stayed unchanged. On reconnect, the exact captured SHA-256 reached one Windows entry, with one receipt after repeat sync. The rebuilt unsigned APK includes the correction from `49ec4cd` and matches the reviewed bundle. Its SHA-256 is `29dcdc5937cc502c02ac76765db9dd31e9149f61eec461fc88cf09208ac3f712`. The earlier preview is archived by hash. Physical capture, SQLite persistence on the phone and signed APK installation remain unverified for the combined source.

Wi-Fi rediscovery reproduced a timeout on the reachable computer in the disposable Android/Windows integration test. The phone now reserves and persists counters in one write before scanning for the computer, while the normal handshake still uses the existing request path. The focused address-change and restart run passed 2/2. The rate-basis, older-PC and permission/conflict run passed 3/3. The intermediate broad run passed through offline restart, interrupted retries, receipt-byte integrity, restore review, revocation and large-register sync before a handshake interception assertion exposed the need to retain the normal request path. All these runs used Node SQLite and a simulated network.

On Vivo V2427, ADB installed `com.kharchabook.lite.pairingtest` and verified the installed APK hash `729064e3b12fbde07d38388f781450ec15f9f3e4fd1fa4ba3ad75add75883e02`. This debug build includes the Photo first fix. The phone went to sleep before native pairing completed. The idle test listener was stopped, preserving the disposable `Vivo Review Plot` fixture on J:. On-device QR, camera, keyboard, restart and signed in-place update are still open.

Gradle rebuilt the unsigned APK from the reviewed rediscovery source at `148a53a`. The bundled CSS, HTML and JavaScript match the staged output. SHA-256 `d52a0c372174d331605d848452f504691a7f50eb1c8df84ffe2383d7edf69614`. The prior unsigned preview is archived separately. The signed public Android release remains 1.0.8 build 108.

## Windows native backup folder picker acceptance

Gate C passed in the packaged Windows 2.6.8 app using its actual native dialog and a disposable database. Folder A saved and persisted, Cancel left Folder A unchanged, and Folder B saved and persisted. The parity matrix now records 127 direct passes, 2 equivalent controls, 0 failures and 480 not individually verified. All four Windows release-critical gates pass. Windows-only GO for release-candidate preparation. [Picker evidence and screenshot hashes](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#actual-windows-folder-picker-acceptance).

Actual 125% Windows display scaling passed for Dashboard, Register, Add/Edit Expense, Backup Settings and the native folder picker. Save and Cancel were visible and unobstructed, and the synthetic ledger stayed identical. Actual 150% and native Android verification remain open. [125% evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#actual-windows-125-display-scaling).

The packaged Project Tools delete confirmation and Recently Deleted register restore passed on synthetic data. Close and Cancel made no delete request. Confirm and Restore preserved both entries, the balance, original IDs, vouchers, timestamps and both attachment hashes. Latest parity counts are 130 PASS, 2 equivalent, 0 FAIL and 477 not individually verified. [Register recovery evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#project-tools-register-deletion-and-recovery).

## Android register search

Standalone search amounts match the amount field exactly. Formatted amounts such as `Rs. 25,000.00` work inside searches with comma or pipe alternatives. Search accepts expense dates in ISO and day/month/year formats and exact voucher queries such as `voucher:V90`.

The Android bundle and the initial **17/17 disposable browser checks** passed on top of the amount sorting draft. The search test covered numeric false positives in descriptions, nearby amounts, formatted alternatives, exact vouchers, dates, sorting, creation-date filtering and an unchanged Windows ledger snapshot. Native Android and actual Windows 150% scaling remain unverified.

Search navigation follow-up: the new regression test reproduced a null focus error after leaving a register with a search refresh pending. Delayed refreshes are now scoped to their register, and focus restoration checks the current screen. The search draft passed **18/18** browser checks. The combined Quiet Precision, amount sorting, Recently Added and search candidate passed **20/20** with synthetic data. Native Android interaction is still tracked separately.

The Android UI also passed **19/19 browser checks** in a disposable integration of the Quiet Precision (`933c8ef`), Amount Sorting (`4357dcc`), Recently Added (`96509ca`) and Search (`8754306`) draft code. The run included Home navigation, offline edit, unknown creation timestamps, exact search with sorting and date filters, and an unchanged ledger snapshot after searching. Browser substitutes handled native Android plugins. The draft PRs remain separate.


## Quiet Precision Android register refinement ╬ô├ç├╢ 2026-11-15

Grouped the always-visible **Sort by** and **Entry creation date** controls into a compact register toolbar. Labels and selectors align in two clear rows, reducing vertical clutter while keeping every choice immediately visible. Search, sorting and date-filter handlers are unchanged. Rebuilt the local Android web bundle from source; no APK was built.

Verification: `npm ci` from the locked Android dependencies, `npm run bundle`, JavaScript syntax checks, and the focused browser screen suite **16/16 passed**. At 360, 392 and 412 px widths, both controls stayed visible with no horizontal overflow. On synthetic entries, Recently Added First + Last 7 Days showed all three rows; clearing the filter restored the same rows and Rs 352,500 filtered ledger total. Browser plugin substitutes were used; native Android display and interactions remain unverified.

Synthetic before/after screen captures: [before](docs/ux-evidence/quiet-precision/android-register-before.png) Γö¼Γòû [after](docs/ux-evidence/quiet-precision/android-register-after.png). No accounting, database, sync, voucher, receipt, or update logic changed. Windows Gate C and actual Windows DPI remain deferred and unverified. PR #2 remains draft.

## Windows-origin expense editing ╬ô├ç├╢ Windows 2.6.7 / Android 1.0.8 (108)

Implemented and tested against disposable data. In Windows Settings ╬ô├Ñ├å Phone Access, choose **Allow register edits** for the specific paired phone and sync the phone once. Android can then queue edits for confirmed register entries offline. Windows still checks permissions, the backup epoch and the ledger revision before posting. The confirmed total stays in place while an edit is pending. Older servers leave the edit queued. Windows-origin edits use direct sync.

Focused checks cover permissions, old-server behavior, offline restart, Windows conflict, backup-epoch mismatch, retries, phone-origin edits, original vouchers and timestamps, receipt hashes and KB-22 amounts.



## Published baseline
Windows 2.6.6 sequence 17 stable and Android 1.0.7 sequence 8 testing prerelease are on the public binary release repository. Physical Android upgrade verification remains outstanding. See the previous KB22 development note for earlier test commands and the KB01╬ô├ç├┤KB21 audit for historical evidence.


## Released Windows 2.6.7 and Android 1.0.8
Windows stable sequence 18 and Android testing prerelease build 108 sequence 9 are published in KHARCHABOOK-LITE-UPDATES. The populated Windows 2.6.4 signed Settings upgrade passed. Packaged Windows single-device authorization and disposable Android client offline, conflict, and direct-sync tests passed. Android release certificate continuity and signed ZIP verification passed. No disposable Android device was attached, so signed APK in-place preservation and on-device Edit UI remain pending.
Anonymous Windows signed feed discovery and installer digest verified. Android APK and ZIP public downloads verified. Windows full offline ZIP remains local because its historical setup binaries contain private examples. No live installs.

Windows startup fix (development): Start with Windows now recognizes Setup-registered custom install paths. Four focused checks passed. Packaged upgrade and Windows sign-in verification pending.

Windows 2.6.8 (signed sequence 19): custom install startup verified in Windows Sandbox. Signed 2.6.7 upgrade preserved the disposable database and attachment hashes. Enabled Start with Windows from General and verified tray launch with --tray. Android remains 1.0.8.

Hosted Android checks: the existing Android 1.0.8 saved repository URL uses /releases/latest/download. Keep the exact Android signed manifest, signature and advertised APK on every new latest Windows release of the shared public updates repository. Verified the public downloads and Android trusted signature, code selection and APK SHA-256. Device install was not performed.

## Quiet Precision development acceptance
The UX branch includes current development history. The attached prototype and PR design specification guided platform CSS changes. Figma was rate-limited. The source inventory captured 1,208 template and handler references before changes. The count is not a functional pass count.
Unsigned packaged Windows Edge checks passed 18 targeted assertions at 1280Γö£├╣720, 1366Γö£├╣768 and 1440Γö£├╣900 across light and dark themes. Overview, exact amount search, register, entry preview, edit form, reachable Save, Cancel and General settings were exercised. Original ledger rows and totals matched. Packaged project suite passed supplier, filters, overall budget, contractor, receipt review, document list and milestone workflows.
Android shares the revised surfaces and Inter font, with source-level browser checks using simulated Android plugins. Full control-by-control acceptance, Windows scaling, native Android keyboard and device workflows remain open. Never ship this as fully verified. No production install or signing.
[Parity matrix](UI_FEATURE_PARITY_MATRIX.md) Γö¼Γòû [before and after evidence](windows/docs/quiet-precision-evidence)

Acceptance evidence: packaged Windows project and schedule suites both passed, including supplier, contractor advances, budget, receipt review, document listing, milestone, photo and correction history flows. The Android browser suite passed 15/15 at 360Γö£├╣760 with simulated native plugins. Stale status assertions were aligned with current text and the denied-edit case now targets a Windows-origin entry.

## Quiet Precision remaining parity acceptance
Baseline: Windows source 2.6.8 (issued stable sequence 19), Android 1.0.8. No application code changes in this acceptance checkpoint.
The static matrix consolidates repeated markup into template controls and retains the old source occurrences for traceability. Runtime-generated choices and all permission/validation branches are still incomplete. See the matrix for explicit evidence rather than inferring a pass from unchanged markup.
Packaged Windows: all eight Settings tabs navigated; Back Up Now and Verify passed; Merge and confirmation-gated Replace preserved disposable register/entry IDs, vouchers, timestamps, total and receipt/supporting-document SHA-256. The separate filtered export test exercised Excel and PDF save, then opened both files independently and verified the in-period Rs 144,900 entry and exclusion of out-of-period entries.
Packaged Windows Edge layout checks at 125% and 150% emulation passed on a 19-entry fixture with long text, large amounts, focus and reduced motion. The narrow register uses its existing compact entry action. Actual Windows display scaling remains unverified.
Source-backed Edge checks passed Bill Book PDF, Project File file upload/reuse/linking/removal and handover, authenticated LAN upload/view, import and bulk delete with History undo, and numeric validation. Prior packaged project and schedule passes reused. No application regression demonstrated. A zoom test locator initially targeted the hidden desktop table below the existing responsive breakpoint; corrected the check to target the visible entry action.
Android browser evidence remains 15/15 from prior acceptance. No disposable Android phone was available. Native keyboard, picker, camera, QR, installation, back navigation and on-device edit confirmation remain unverified. Advanced Settings actions, manual transfer UI, all export variants, shortcut coverage and all remaining matrix items are pending. PR stays draft.

- Quiet Precision draft: 14 additional risk-based workflows passed. [Evidence and remaining gates](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md).

## Release-critical follow-up
Five additional redesigned packaged Windows workflows passed: (1) manual encrypted transfer, password validation, cancelled unlock, correct unlock, Merge and Undo; (2) report logo upload, reload persistence and removal; (3) category rename cancellation/save and reorder; (4) receipt viewer invalid replacement rejection, successful replacement, cancelled removal and confirmed removal; (5) slash, Q, V, N and Escape with an unsaved draft restored on reopen and no posted transaction. Scripts: e2e_quiet_precision_critical.cjs and e2e_quiet_precision_critical_follow.cjs. IDs, vouchers, amounts, creation timestamps and totals were unchanged where checked. Prior attachment hash and API recovery results remain the evidence for byte integrity and recovery; viewer removal recovery was not exercised through the UI.
Windows NO-GO remains: redesigned device grant/revoke and denied UI after revocation, signed feed save/check/download/ready cancellation, backup destination and password settings, and receipt recovery through Recently Deleted still need direct UI evidence. Native Windows scaling and native Android checks remain separate unverified gates. No application code, live data or published releases changed.


## Quiet Precision final Windows gates ╬ô├ç├╢ 2026-11-15

Packaged PR #2 disposable acceptance: Phone Access grant/revoke and denied edit **PASS** using an encrypted simulated paired client; signed update feed save/check/download/ready/cancel, invalid feed, and current-version response **PASS**; receipt removal and Recently Deleted restoration with attachment SHA-256 and ledger identity checks **PASS**. Backup destination persistence/validation and encrypted backup/password/restore checks passed inside the app, but actual native Windows folder picker selection/cancel remains **UNVERIFIED**, so Gate C is not closed. Windows-only recommendation remains **NO-GO pending that native dialog check**.

Matrix updated: 609 unique static controls, 126 PASS, 2 covered by equivalent, 0 confirmed FAIL, 481 NOT TESTED. Do not interpret the 17 added control rows or these four workflow results as full parity. Android native/device checks and actual Windows DPI checks remain unverified. Evidence and limitations: [Quiet Precision risk acceptance](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md). No application behavior changed; PR remains draft.

## Native Windows acceptance follow-up ╬ô├ç├╢ 2026-11-15

Gate C remains UNVERIFIED. Desktop access failed at initialization with OS error 3 before the native folder dialog could be exercised. Actual 125% and 150% scaling were also unverified. Windows-only NO-GO remains pending the picker check. See [risk acceptance evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md). Matrix counts are unchanged.

## Desktop access diagnosis ╬ô├ç├╢ 2026-11-15

Targeted recovery confirmed the desktop runtime still fails before plain JavaScript execution after a kernel reset. The exact missing internal path remains unknown. Active Windows console session and installed Node were verified. The packaged disposable Windows 2.6.8 app independently started and passed its health check, then its isolated process was closed. Native picker and actual 125%/150% DPI remain UNVERIFIED. No application defect was demonstrated. Windows-only NO-GO and all matrix counts remain unchanged. Detailed environment and package evidence is in windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md.

## Android register amount sorting

Added **Amount (highest first)** to the Android register Sort by control. Existing Expense Date and Recently Added First options remain, and sorting composes with the existing text/exact-amount search and Today/Yesterday/Last 7 Days entry-creation filters. Equal amounts keep newer known entry-creation times first. This changes presentation order only.

Focused UI test added to `android/test/screens.mjs` using the existing synthetic Plot fixture. JavaScript syntax checks passed. After `npm ci` using the existing lockfile, the focused browser screen test passed 15/15. It verified descending amount sort, combined exact/text search, the Last 7 Days filter, and identical ledger IDs, vouchers, creation timestamps, amounts and signed totals before/after sorting. Native Android interaction remains unverified. The updated UX base was then merged into PR #3 without rewriting history; the combined screen suite passed 16/16, including descending Amount sorting, composed search/date filters, responsive controls, and unchanged ledger identities/totals.

===== MAIN HISTORY PRESERVED (integrated from current main) =====
## 2026-11-22 ╬ô├ç├╢ Owner reassigns Windows + Android to OpenCode (docs-only)

Exact owner direction: **"kiro ni opencode kry ga sb"**. Effective immediately, OpenCode owns both Windows and Android development, sync, bug fixing, testing, build/release preparation and handoff. All prior Kiro-ownership notes remain dated history only; no further Kiro coordination is required. Prepare a source-grounded Android development plan instead of stopping at the real-phone checklist.

Android 1.0.9 still remains the latest verified APK; there is no new Android build or real-device PASS claimed by this documentation change. Start by locating its actual source and reproducible build, then identify compatibility/UX gaps and implement in isolated worktrees. Preserve the existing Windows-authoritative encrypted sync, no duplicate expenses/journals, exact receipt SHA/IDs/vouchers, and run Windows + Android regressions. External real-phone verification and professional accountant review remain pending. PR #74 stays open/unreleased under owner's hold; existing release gates and tax/multi-currency deferral unchanged.

Documentation-only update. No source, APK, installer, schema, financial data, signing key or app installation changed.

## 2026-11-22 ╬ô├ç├╢ PR #74 financial review follow-up (tested source, OPEN / UNRELEASED)

PR #74 (`feature/unpaid-bill-receipt`) par financial review me ek real evidence gap mila: fully-unpaid bill par staged receipt (`bill:<id>`) accountant receipts ZIP me nahi aati thi jab tak pehli payment usse expense par move na kare. Reproduce: naya test pehle `400 != 200` fail hua. Fix `windows/app.py::build_receipts()` me: bills ko (archived bills bhi, kyunki archive soft flag hai) invoice-date range se include kiya, SHA se dedup, taake payment ke baad receipt do baar na aaye. Commits `96a4b35` + `298e5a5` + `2b92d18` push hue; PR #74 **OPEN hi hai**, koi merge/sign/publish/release nahi.

- **Naye tests:** archived unpaid bill ki receipt bhi ZIP me (pehle `400 != 200` fail, phir fix); export date-range filter + post-payment dedup; reversal/unlink receipt trace (bytes SHA unchanged, settlement history + `unlinked_at` preserved); naya `windows/tests/test_accountant_handover.py` ╬ô├ç├╢ bill ╬ô├Ñ├å staged receipt ╬ô├Ñ├å first part payment ╬ô├Ñ├å account/party ledger, TB, P&L, BS ╬ô├Ñ├å original voucher/date ╬ô├Ñ├å receipt SHA-256 ╬ô├Ñ├å review flags, aur unknown facts disclosed-not-guessed.
- **Gates:** focused unpaid-receipt **16/16 OK**, handover **2/2 OK**, final full Python suite **247 OK/4 skipped** (archived-receipt fix ke baad), sync **41/41 OK**, `py_compile` + `node --check` OK, focused Edge e2e **PASS**, 4 regression Edge e2e **ALL PASS**. Sab disposable data; live data/installed app/signing key untouched.
- **Evidence PR #74 par:** https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/74#issuecomment-7080817220 (initial), https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/74#issuecomment-7080895948 (final 246 gate), https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/pull/74#issuecomment-7081091675 (archived receipt + 247 gate)
- **Pending external verification:** real-phone Android 1.0.9 sync (`docs/ANDROID_SYNC_ACCEPTANCE.md`, Kiro) aur real books ka professional accountant review (`docs/ACCOUNTANT_HANDOVER_CHECKLIST.md`). Tax/multi-currency owner-deferred (`T-No`, `M-No`). Is kisi se bhi owner-verified ya released claim nahi kiya gaya.

## 2026-11-22 ╬ô├ç├╢ Windows 2.7.10 released (branch `fix/billless-export-receipt-count`, sequence 37)

Audit ke dauran ek accuracy bug mila: 2.7.9 me bill-less Shared Bill group ke liye `/api/ledger` par `att=1` aa raha tha, aur PDF/Excel statement (`?receipts=1`) me "Saved item 0 Γö¼Γòû 1 receipt" likha jata tha ╬ô├ç├╢ jabki receipt mojood hi nahi thi. Fix: export route me shared group ka count tabhi add hota hai jab `bill_id` ho; `project_file.py` me bhi explicit guard. Register clip aur viewer 2.7.9 jaisa hi rehte hain (missing bill mark rehta hai). Koi schema/data-format change nahi (12).

- **Evidence:** bug pehle reproduce hua (PDF text me "1 receipt"), phir fix ke baad `test_shared_bill_retro` **6/6 OK**; wider `test_shared_bill + test_shared_bill_retro + test_projectreport + test_kb22_rate_basis + test_register_edits` **26/26 OK**; full Python suite **167 OK/4 skipped**; sync subset **37 OK**; 6 fresh-disposable Edge e2e **PASS** (`e2e_shared_bill_noreceipt`, `e2e_shared_bill`, `e2e_shared_bill_retro`, `e2e_easyaccounting`, `e2e_accounting`, `e2e_windows_daily_integration`); `py_compile` OK; `check_build_version.py 2.7.10` OK.
- **Release:** PyInstaller + NSIS EXIT 0; installer SHA-256 `79b74be3aee6b0d0aee172c76788ab23578a576a97da731d39cbcf683918cf02` (20,810,420 bytes); NEW Sandbox 2.7.9╬ô├Ñ├å2.7.10 **PASS**; live seq 36 ╬ô├Ñ├å signed 37; `windows-v2.7.10` 7 assets; `verify_public_release.py --expect-version 2.7.10 --expect-sequence 37 --from-version 2.7.9 --from-schema 12` **PASS**; Android 1.0.9 byte-for-byte. Signing key sirf path se; live data/installed app untouched.
- **Status:** originally **released**; ab **owner-confirmed for install + daily use only** (owner: "Haan, confirm hai"). Is confirmation ne export fix, receipts/restore/report paths, phone sync ya accountant review ko owner-verified nahi kiya ╬ô├ç├╢ wo test/Sandbox evidence par hi hain. 2.7.9 alag se install + Shared Bill clip/viewer ke liye confirmed tha.

## 2026-11-22 ╬ô├ç├╢ Windows 2.7.9 owner-confirmed; remaining issues reconciled (docs only)

Owner exact confirmation: "KharchaBook 2.7.9: Install status Haan, install ho gayi; Shared Bill paperclip/viewer status Haan, dono kaam kar rahe hain." Update 2.7.9 signed seq 36 from 'released' to **owner-confirmed for install and Shared Bill paperclip/viewer only**. The earlier clip/viewer bug is now confirmed fixed in actual owner use; no claim about all receipt upload paths, professional reports or phone sync.

Remaining: (1) ordinary form for a fully unpaid supplier bill still refuses a pending receipt ('windows/static/app.js' guard) ╬ô├ç├╢ separate work needed for an invoice-to-payable attachment without inventing payment or double posting; (2) Android 1.0.9 real-phone sync check with 2.7.x pending (Kiro); (3) professional review of actual accounting records and unresolved account/payment/opening-balance facts as applicable pending (Sandbox and report tests already passed); (4) optional accounting column tooltips low priority. PO, full inventory costing, roles and Android accounting summaries deferred/out of immediate approved simple-entry scope; tax and multi-currency owner-deferred.

Documentation-only status update: no application code, schema, financial data, signed release, installation or new tests changed by that confirmation.


## 2026-11-22 ╬ô├ç├╢ Windows 2.7.9 released (branch `fix/shared-bill-noreceipt-clip`, sequence 36)

Owner ki current complaint: "group viewer ni khul rha koi clip ni" ╬ô├ç├╢ "No receipt yet" ke saath banaye gaye Shared Bill group me clip aur viewer dono gayab the. Root cause `windows/purchase_groups.py::by_register()` tha: ye sirf un groups ko return karta tha jinke paas `attachment_id` ho. Fix me bill-less groups bhi `bill_id=None` ke saath register me aate hain; `app.py` me `attachments.get()` calls guard hue; viewer me naya receipt upload section aur auto-upload add hua. Koi nayi table, expenses column, journal code ya schema change nahi ╬ô├ç├╢ data format 12 hi hai.

- **Gates (sab disposable data par):** focused `test_shared_bill_retro` **5/5 OK** (naya bill-less group test: clip, viewer reference, upload, rows/counts unchanged); naya `e2e_shared_bill_noreceipt.cjs` **PASS** (clip ╬ô├Ñ├å viewer ╬ô├Ñ├å upload, 1280 light/dark screenshots); purane `e2e_shared_bill.cjs` + `e2e_shared_bill_retro.cjs` **PASS**; required core e2e `e2e_easyaccounting.cjs`, `e2e_accounting.cjs`, `e2e_windows_daily_integration.cjs` **PASS**; full Python suite **166 OK/4 skipped**; sync subset **37 OK**; `py_compile` + `node --check` OK; `check_build_version.py 2.7.9` OK.
- **Build/Sandbox/Publish:** PyInstaller 6.22.3 + NSIS EXIT 0; installer SHA-256 `14c4be3ac33ccd201cc42f9eec4e2b19939b8b7bd08d3c0ef414452233db41cd` (20,811,511 bytes). NEW Sandbox 2.7.8╬ô├Ñ├å2.7.9 **PASS** (`J:\KharchaBook_Dev\QA\Windows-2.7.9-Candidate\sandbox-evidence\result.txt` + test.log: data/IDs/vouchers/Rs 11,050/receipt+document SHA/backup/rollback/trial balance/P&L/BS/journal/summary/dialogs). Live feed seq 35 confirm, next 36; signed seq 36; `windows-v2.7.9` 7 files ke saath publish; `verify_public_release.py --expect-version 2.7.9 --expect-sequence 36 --from-version 2.7.8 --from-schema 12` **PASS**. Signing key sirf path se pass hua; live data/installed app touch nahi hue; Android 1.0.9 byte-for-byte carry hua.
- **Status:** Initially released; **owner-confirmed (2026-11-22)** for installation and Shared Bill paperclip/viewer as recorded in the latest entry above. Fix + docs PR #70 merged (c965d46, 2026-11-22).

## 2026-11-22 ╬ô├ç├╢ Windows 2.7.8 released (branch `codex/windows-2.7.8-candidate`, sequence 35)

Release runbook follow kiya, sab gate pass hone par hi sign/publish hua. Candidate `main` tree `e22bd6a`/`828f966e` se branch hua; `VERSION` 2.7.7╬ô├Ñ├å2.7.8 patch bump sirf `windows/app.py`, `windows/packaging/KharchaBook.nsi`, `windows/packaging/version_info.txt` me (CRLF preserve), `check_build_version.py 2.7.8` OK. Koi schema change nahi (data format 12).

- **Gates (sab evidence ke saath):** combined verified tree 227 tests OK/4 skipped, 8/8 key Edge e2e PASS, sync 41/41, backup/restore/merge 4/4; candidate full suite **227 OK/4 skipped**; PyInstaller (6.22.3) + NSIS build EXIT 0; installer SHA-256 `c3eff397bd4968af66b6de52a7b99ae6c124a1cc6b8167d149f8fc8d50f584c0`; live feed seq 34 confirm, next 35; NEW Sandbox 2.7.7╬ô├Ñ├å2.7.8 **PASS** (`result.txt` PASS + poori `test.log`: data/ID/voucher/timestamp/Rs 11,050/receipt-document SHA/backup/rollback/trial balance/P&L/balance sheet/journal/summary/dialogs); `verify_public_release.py --expect-version 2.7.8 --expect-sequence 35 --from-version 2.7.7 --from-schema 12` **PASS** (signature OK, 2.7.7 ko 2.7.8 offered, Android 1.0.9 byte-for-byte).
- **Release:** `windows-v2.7.8` (KHARCHABOOK-LITE-UPDATES) 7 files ke saath publish; signing key sirf path se pass hua (`I:/kharchabook-release-signing-key.pem`) ╬ô├ç├╢ open/copy/print nahi. Android 1.0.9 files byte-for-byte carry hue (hash compare OK). Real live data (`I:/KharchaBook_Data`, installed app) touch nahi hua.
- **Scope:** Shared Bill (multi-line + retro grouping), ordinary-form unpaid/part payment, per-entry paid-from review, adjustment hard-gate, stale accounting baseline fixture fix ╬ô├ç├╢ sab already merged in `main` via #59/#60/#61/#62/#63/#64 + topology repair #65.
- **Status:** **owner-confirmed (2026-11-22).** Owner ne bataya: "1. haan dikh rhi or install krli / 2. haan / 3. hn ni ai" - 2.7.8 Settings -> Software Updates me dikha aur install hua, roz ki entry + Mera Hisaab chal rahe hain, Shared Bill/udhaar me koi dikkat nahi. Is jawab ke baad 2.7.8 `released` se `owner-confirmed` hua. Scope: jo poocha gaya wo hi confirm hua; accountant reports owner-verified nahi, unka evidence test/Sandbox gates hain. Evidence: `J:\KharchaBook_Dev\QA\Windows-2.7.8-Candidate\sandbox-evidence\`, `J:\kb-windows-278-candidate\windows\release\`.

## 2026-11-22 ╬ô├ç├╢ Documentation alignment only (branch `docs/opencode-goal-alignment`)

Documentation-only task: reconcile the six goal/status docs to the latest verified source, branches, merged PRs and release records. No application code, schema, version, installer, signing key or production data touched; no release/install/merge.

- **Verified evidence used:** `main` @ `91db0b9` (PR #58), `windows/app.py` `VERSION='2.7.7'`, `windows/store.py` `SCHEMA_VERSION=12`. Merged PRs inspected via `gh pr list --state merged --base main` (latest #52 payroll ╬ô├Ñ├å #58 owner closure); live Windows 2.7.7 seq 34 confirmed in `docs/RELEASE_RUNBOOK.md` and prior release logs. Shared Bill inspected as uncommitted local work on `J:/kb-shared-bill` `feature/shared-bill` (`windows/purchase_groups.py`), not merged/released.
- **Central principle recorded verbatim (owner 2026-11-22):** "Simple entries for the owner, automatic accounting in the background, professional accounting access for an accountant." Added to `docs/MASTER_GOAL.md`, `docs/OPENCODE_GOAL.md`, `docs/TRACKER.md`, `docs/QUICKBOOKS_GAP_LIST.md`.
- **Docs updated:** `docs/MASTER_GOAL.md`, `docs/OPENCODE_GOAL.md`, `docs/TRACKER.md`, `docs/QUICKBOOKS_GAP_LIST.md`, `PROGRESS.md` (this entry), `HANDOFF.txt`. Dated historical records preserved; stale "current" statements superseded with dated notes, not silently rewritten.
- **Categorisation added:** released (2.7.0 accounting ╬ô├Ñ├å 2.7.7 payroll), implemented-but-not-released (per-entry paid-from review on reviewed draft PR #61; none of this work is merged on verified `main`), partial (Shared Bill on draft PRs #60/#62; simple stock count vs full inventory), missing (POs, tax/multi-currency deferred, roles, Android summaries, full inventory valuation), newly approved requirements (the central principle + real-world payment differences + shared-bill direction, not yet built).
- **Correction flagged, not acted on:** `docs/RELEASE_RUNBOOK.md` release log skips the 2.7.5 row (2.7.4╬ô├Ñ├å2.7.6) although 2.7.5 shipped F4/F5/F6 (release-note log 2026-11-21 08:34:21Z, seq 32). Left unchanged here (not in this task's file list); noted in `docs/TRACKER.md` for a later docs-only fix.
- **Status of this task:** documentation changed and committed on an isolated branch, private reviewable PR opened to `github/main`, **not merged**. No tests run (no code change); no packaging/signing/publishing.

## Windows 2.7.7 released - 2026-11-21

Windows 2.7.7 (data format 12 unchanged) published as latest stable in KHARCHABOOK-LITE-UPDATES (windows-v2.7.7, signed update sequence 34, live+1 from 2.7.6/seq 33). Simple Payroll only; no UI/UX regression, no accounting posting, no attendance/overtime/tax, no live data touched.

- Owner choices (2026-11-21): I-OK, P-Yes, T-No, M-No.
- Feature (PR #52 merged 3a87f9b94e40a8e1ccb07d52d740e8e30c43ffb0): Payroll section (windows/payroll.py, app.py /api/payroll,/api/payroll/save, static/accounting.js). app_meta payroll_v1; salary/payment/advance-loan deduction; balance=due-paid-advance. No schema bump.
- Tests: test_payroll 3/3 OK, test_inventory 3/3 OK. Step-2 Ran 159 tests in 446.597s OK (skipped=4). Sync subset no Relay Ran 37 tests in 157.666s OK. Edge e2e PASS: e2e_payroll, e2e_easyaccounting, e2e_accounting; e2e_windows_daily_integration first timeout clean rerun PASS.
- Build/Sandbox/Publish: PyInstaller+NSIS PASS; SHA256 F1FECB50892BD910280062AA703725842130A7F6DDA4737220C6964408EFCF88. NEW Sandbox 2.7.6->2.7.7 PASS (QA/Windows-2.7.7-Candidate, schema 12). Signed seq 34; Android 1.0.9 byte-for-byte. verify_public_release.py --expect-version 2.7.7 --expect-sequence 34 --from-version 2.7.6 --from-schema 12 PASS.

## Windows 2.7.6 released ╬ô├ç├╢ 2026-11-21

Windows 2.7.6 (data format 12 unchanged) published as latest stable in `KHARCHABOOK-LITE-UPDATES` (`windows-v2.7.6`, signed update **sequence 33**, live+1 from 2.7.5/seq 32). Simple Stock Count (Inventory) only; no UI/UX regression, no accounting posting, no avg/FIFO, no live data touched.

- **Feature (PR #49, merged `8f7a0b32cb91a1b8b8383dcd433db0cfd45ce4c7`):** Stock Count section per register (`windows/inventory.py`, `app.py` routes `/api/inventory`, `/api/inventory/save`, `static/accounting.js`). App-meta `inventory_stock_v1`; in/used/adjust/left; optional linked expense validated to same register. Schema unchanged.
- **Tests (disposable, TEMP/TMP on J:):** `py_compile` PASS; `windows.tests.test_inventory` **3/3 OK**. Step-2 18 modules **`Ran 153 tests in 723.714s, OK (skipped=4)`**. Sync subset no Relay (`Sync SyncReadFiles SyncCommittedEdit VoucherAuditOwnership`) **`Ran 37 tests in 98.249s, OK`** (known `test_v24` ModuleNotFoundError fixed by inlining xlsx helper in `test_sync.py`, no Relay). Edge e2e PASS: `e2e_inventory_stock.cjs`, `e2e_easyaccounting.cjs`, `e2e_accounting.cjs`, `e2e_windows_daily_integration.cjs`.
- **Build/Sandbox/Publish:** PyInstaller 6.22.3 + NSIS PASS; installer SHA256 `D487DEE7141CF8834E8E4AD5AEAF2B762F0F70D778A29EE53E189F545CF7A230`. NEW Sandbox 2.7.5->2.7.6 PASS (`J:\KharchaBook_Dev\QA\Windows-2.7.6-Candidate`, schema 12, `result.txt` PASS, test.log PASS lines incl. data/IDs/vouchers/timestamps/Rs 11,050/receipt+doc SHA256/backup verify/trial balance/dialog checks). Signed manifest seq 33; published 7 assets with Android 1.0.9 files carried byte-for-byte from 2.7.5. `verify_public_release.py --expect-version 2.7.6 --expect-sequence 33 --from-version 2.7.5 --from-schema 12` **PASS**.


## 2026-11-21 - F6 audit log view (tested on branch, unreleased)

- **Branch:** `codex/windows-audit-log-view` (from `origin/main@16ad07a`, schema 12 unchanged). Not released/published/merged; no live data touched.
- **What:** read-only Audit Log in Accounts over existing append-only `history` (filters: register, action, record/entity, date range, text search; paging). No edit/post/delete/mutation; corrections remain on normal screens. No desktop multi-user/roles/permissions added.
- **Code:** `windows/auditlog.py` (new), `windows/app.py` (`GET /api/accounting/audit-log`), `windows/static/accounting.js` (Audit Log section/tab), `windows/tests/test_auditlog.py`, `windows/tests/e2e_audit_log_view.cjs`.
- **Disposable evidence (never live data/signing key):** `py_compile` (`app.py`,`auditlog.py`,`tests/test_auditlog.py`) OK; `node --check` (`static/accounting.js`,`tests/e2e_audit_log_view.cjs`) OK. `windows.tests.test_auditlog` **3/3 OK** (read-only no-mutation, filters/search, invalid-input rejection). Changed-area Edge e2e `e2e_audit_log_view.cjs` **PASS** on fresh disposable server ("PASS Edge Audit log view: read-only over existing history, filters, no mutation", screenshots `audit-log-view.png`, `audit-log-filter.png`).
- **Regressions/gates:** full runbook step-2 Python suites and required regression e2e/Sandbox/build-sign not completed in this environment (no signing key path or Windows Sandbox/build-sign access; low disk space also caused environment-only "Not enough free space for a safe database snapshot" failures in some backup-related suites when attempted). Existing behavior unchanged by code; changed-area and unit gates above PASS.
- **Next:** PR **#45** open to `main` (`codex/windows-audit-log-view`, commits `1e9c6ff`, `ba66933`). Complete remaining runbook gates (merge/review, full step-2 suites, required regression e2e, build/sign, NEW Sandbox upgrade vs live 2.7.4 seq 31, live-feed seq live+1, publish, `verify_public_release.py` PASS) when signing key path + Windows Sandbox/build-sign access available. F4+F5 merged to `main` unreleased (live 2.7.4 seq 31); auto-publish per standing approval only when every runbook check passes. Inventory/payroll/tax/multi-currency awaiting explicit owner choices.

## 2026-11-21 - F5 estimates to invoices (tested on branch, unreleased)

- **Branch:** `codex/windows-estimates-to-invoices` (from `origin/main@83e9c97`, schema 12 unchanged). Not released/published; no live data touched.
- **What:** customer estimates/quotations as non-posting drafts stored additively in `app_meta` (`receivable_estimates`). No revenue, receivable, journal, or cash is recorded until explicit convert; convert creates a real invoice through existing `receivables.create`/`accounting.on_invoice` with deterministic op id `sha256('estimate-convert:'+estimate_id)[:32]` (idempotent). Draft edit/archive supported; converted estimates linked/immutable; archived cannot convert. Existing invoice/receipt/aging/statement flows and numbers unchanged.
- **Code:** `windows/estimates.py` (new), `windows/app.py` (GET/POST `/api/receivables/estimates`, `/edit`, `/archive`, `/convert`), `windows/static/receivables.js` (Estimates section, New/Edit/Convert/Open invoice), `windows/tests/test_estimates.py`, `windows/tests/e2e_estimates_to_invoices.cjs`.
- **Disposable evidence (never live data):** `py_compile` (`estimates.py`,`app.py`,`receivables.py`,`test_estimates.py`) OK; `node --check` `receivables.js` and `e2e_estimates_to_invoices.cjs` OK. Python: `windows.tests.test_estimates` **3/3 OK**; regressions `windows.tests.test_receivables` **9/9 OK**, `windows.tests.test_easyaccounting` **16/16 OK**. Sync subset no Relay (`Sync SyncReadFiles SyncCommittedEdit VoucherAuditOwnership`): **37 tests, 1 known runbook-documented `ModuleNotFoundError: No module named 'test_v24'`** (same as prior). `windows/tests/e2e_estimates_to_invoices.cjs` added for fresh disposable changed-area server flow.
- **Backup/restore:** replace restore preserves DB/app_meta (estimates included). Selective Merge does not yet include estimates (additive, no existing behavior changed).
- **Gates remaining for release (per standing approval/runbook):** full step-2 Python suites, required Edge e2e on fresh disposable servers (`e2e_easyaccounting`, `e2e_accounting`, `e2e_windows_daily_integration` + changed-area/regression as applicable), PR merge, build+version consistency, NEW Sandbox upgrade PASS vs current live (2.7.4 seq 31), live-feed seq = live+1, then publish and `verify_public_release.py` PASS. Sandbox/build/sign not executed in this session.
- **Next:** open PR for F5; complete remaining gates before any release. Then F6 audit log view. Inventory/payroll/tax/multi-currency: plain-language design notes sent, awaiting explicit owner choice.

## Windows 2.7.4 released ╬ô├ç├╢ 2026-11-21

Windows 2.7.4 (data format 12 unchanged) is published as the latest stable release in `KHARCHABOOK-LITE-UPDATES` (`windows-v2.7.4`, signed update **sequence 31**, live+1 from 2.7.3/seq 30). Speed/reliability update, same screens and same numbers (disposable data only; no UI/UX/feature/output change; no live data touched).

- **Task A (`39ef7f5`, `windows/app.py`, tests):** coalesced after-save recovery backups (quiet period, <=1 running + 1 pending, same guarantee) with flush on clean exit/shutdown and before restore/backup/update/rollback/preflight/delete; keeps `CHANGE_STATE`/`X-KB-Recovery-Warning`/settings status/daily `Change daily YYYY-MM-DD.kbackup` naming/pruning. Targeted disposable PASS (4).
- **Task B (`997d3ca`, `windows/accounting.py`, `windows/easyaccounting.py`, `windows/trialbalance.py`, `windows/profitloss.py`, `windows/balancesheet.py`, `windows/projectreport.py`, `windows/project_file.py`):** removed accounting/report N+1 with request-scoped bulk cache/load, grouped journal/journal-line/expense queries, dict lookups and reused report data; outputs identical. Added deterministic seeded full-output regression `windows/tests/test_accounting_reports_regression.py` + `windows/tests/fixtures/accounting_reports_regression.json` (1/1 OK) and perf harness `windows/tests/perf_accounting.py`.
- **Perf (disposable 5k entries/4 registers, median ms, targets met):** before save 1.2, summary 1627.1, account_ledger 406.5, trial_balance 0.2, trial_balance_register 495.9, profit_loss 499.7, balance_sheet 418.8, project_report 413.3. After save 1.3, summary 96.0, account_ledger 68.3, trial_balance 0.3, trial_balance_register 74.1, profit_loss 72.4, balance_sheet 74.6, project_report 41.8 (**save <60 ms, each Accounts screen <200 ms**).
- **Tests/gates (disposable):** targeted accounting/report suites 56 OK. Runbook step-2 Python suites **153 tests, 1 known-flaky `test_backend.T.test_csrf_and_dns_rebinding_blocked`** (`WinError 10053`) in full run, **isolated rerun PASS** (skipped=4). Sync subset (no Relay) **37 tests, 1 known runbook-documented `ModuleNotFoundError: No module named 'test_v24'`**. Edge e2e (fresh empty disposable servers, `QP_DISPOSABLE=1`): `e2e_easyaccounting.cjs` PASS, `e2e_accounting.cjs` PASS, `e2e_windows_daily_integration.cjs` PASS, `e2e_budget_vs_actual.cjs` PASS, `e2e_receivable_payable_aging_statements.cjs` PASS, `e2e_bank_statement_import.cjs` PASS.
- **Build/release (all checks PASS, standing publish approval 2026-11-21):** version bump `9a42a5f`, `check_build_version.py 2.7.4` consistent. Installer `KharchaBook-Lite-Setup-2.7.4.exe` SHA-256 `9cd2aef3047ed52cb381390e052c8300069b0dae51d9792783dc551f1df5b4c3` (20,748,895 bytes). **NEW Windows Sandbox upgrade 2.7.3->2.7.4 (schema 12->12) PASS** ╬ô├ç├╢ `J:\KharchaBook_Dev\QA\Windows-2.7.4-Candidate-20261121a\sandbox-evidence\result.txt` PASS, `test.log` all PASS (same DB/IDs/vouchers/timestamps/Rs 11,050/receipt+document SHA-256/verified pre-upgrade backup/original rollback binary, dialogs 1280x720+1024x600 light/dark). Android 1.0.9 byte-for-byte. `verify_public_release.py --expect-version 2.7.4 --expect-sequence 31 --from-version 2.7.3 --from-schema 12` **PASS** (signature OK, 2.7.3 offered 2.7.4, Android present). PRs #34/#30/#37 superseded/closed with comments; #38/#39/#40/#41/#36 merged.

## Windows Feature 4 - Recurring entries ╬ô├ç├╢ tested source, unreleased (branch `codex/windows-recurring-entries`) ╬ô├ç├╢ 2026-11-21

Built on `origin/main@5d7c0a9` (data format/schema 12 unchanged, additive `app_meta` state). Gap: no recurring templates/scheduled posting existed.

- **What is added (additive, opt-in, explicit confirm only):** recurring templates (monthly day-of-month) with due detection on Summary/Overview; **no silent auto-post**. Explicit **Post** (confirm/double-action flow) creates a real expense in the existing posting path, records `recurring_post` in History and stores a `recur-*` batch mark for that period (idempotent per period). Explicit **Skip** records `recurring_skip`. **Undo** of the batch removes the posted entry and makes the period due again (reversible). Backup **Merge** can include recurring templates additively/opt-in (`include_recurring`), no overwrite/inference. Existing UI/flows preserved.
- **Code:** `windows/recurring.py`, `windows/app.py`, `windows/easyaccounting.py`, `windows/backup.py`, `windows/static/accounting.js`, `windows/static/app.js`, `windows/static/features.js`.
- **Tests (disposable data/ports only, never live data):** unit `windows.tests.test_recurring` **5/5 OK**; `test_easyaccounting` **16/16 OK**. Runbook step-2 Python suites: **151 tests, OK (skipped=4)**; `test_template_durability` had one transient `WinError 10053` in full-suite context but **3/3 OK** isolated and specific case OK on rerun. Sync subset no Relay: **37 tests, 1 known runbook-documented `ModuleNotFoundError: No module named 'test_v24'`**. Edge e2e (fresh disposable servers, `QP_DISPOSABLE=1`): `e2e_recurring_entries.cjs` **PASS**, `e2e_easyaccounting.cjs` **PASS**, `e2e_accounting.cjs` **PASS**, `e2e_windows_daily_integration.cjs` **PASS**. Static: `py_compile`/`node --check` OK. Evidence: `windows/docs/ux-evidence/recurring-entries/` (1280/480, light/dark). Not packaged/signed/published/merged. PR **#43** open.

## Windows 2.7.3 released ╬ô├ç├╢ 2026-11-21

Windows 2.7.3 (data format 12 unchanged) is published as the latest stable release in `KHARCHABOOK-LITE-UPDATES` (`windows-v2.7.3`, signed update **sequence 30**, live+1 from 2.7.2/seq 29). One branch `codex/windows-2.7.3-release` contains all three features:
- **F1 Budget vs actual (by head, per register):** head budgets per expense head per project/register with Budget|Spent|Left|% and plain on-track/close/over checks (actuals from reviewed register entries, respects date filters; 1200/plot acquisition asset and unreviewed/unclassified excluded). Existing Project Budget/flows unchanged. (PR #38)
- **F2 Receivable/payable aging and statements:** read-only aging buckets 0-30/31-60/61-90/90+ for open receivables/payables (future-due in 0-30; no-due-date and needs-review shown separately, never guessed; paid/archived excluded). Supplier/customer statements (PDF/Excel) reuse existing ledger exports for a single reviewed/linked party, no invented figures. (PR #39)
- **F3 Bank statement CSV/Excel import:** import to Bank Reconciliation with preview/mapping/date-format choice and explicit confirm; imported rows are external uncleared evidence only ╬ô├ç├╢ nothing posted to books, nothing matched automatically. Possible duplicates/repeated rows flagged for review. (PR #40)

**Checks (all PASS, standing publish approval 2026-11-21):** Python suites **152 OK (skipped 4)**; sync subset no Relay **37 tests, 1 known runbook-documented `ModuleNotFoundError: No module named 'test_v24'`**. Edge e2e (fresh disposable servers, `QP_DISPOSABLE=1`): `e2e_easyaccounting` PASS, `e2e_accounting` PASS (stabilized `d561fe3`), `e2e_windows_daily_integration` PASS, `e2e_budget_vs_actual` PASS, `e2e_receivable_payable_aging_statements` PASS, `e2e_bank_statement_import` PASS. Build: `check_build_version.py 2.7.3` consistent; PyInstaller+NSIS OK. Installer `KharchaBook-Lite-Setup-2.7.3.exe` SHA-256 `6288d7ff538bdfbbf13f5c5392143cf7d3b4af7903f89554c2ad1eff63a8e4a6` (20,742,558 bytes). **NEW Windows Sandbox upgrade 2.7.2╬ô├Ñ├å2.7.3 (schema 12╬ô├Ñ├å12) PASS** ╬ô├ç├╢ `J:\KharchaBook_Dev\QA\Windows-2.7.3-AllFeatures\sandbox-evidence\result.txt` PASS; `test.log` all PASS (Summary/paid-from/Overview reconciles, data format 12/TB/P&L/BS/journal, same DB/IDs/vouchers/timestamps/Rs 11,050/receipt+document SHA-256/verified pre-upgrade backup/original rollback binary, dialogs 1280x720+1024x600 light/dark, rows/voucher/total unchanged). Android 1.0.9 byte-for-byte. `packaging/verify_public_release.py --expect-version 2.7.3 --expect-sequence 30 --from-version 2.7.2 --from-schema 12` **PASS** (signature OK, 2.7.2 offered 2.7.3, Android present). PRs #37/#38/#39/#40 merge to `main` in order pending; #34/#30 to close as "Superseded, already in main". Live data not touched.

## Windows Feature 3 - Bank statement CSV/Excel import ╬ô├ç├╢ tested source, released in 2.7.3 (branch `codex/windows-bank-statement-import`) ╬ô├ç├╢ 2026-11-20

Built on top of Feature 2 head `77e4349` (stacked on F1/F2, schema/data format 12 unchanged). Gap analysis reconciled before coding (`docs/ACCOUNTING_GAP_ANALYSIS.md`). No packaging/signing/publishing/merge/install; no live data touched.

- **What is added (additive, evidence-only, existing UI/UX/flows preserved):** "Import statement file" (CSV/Excel) in existing Bank Reconciliation with preview, column mapping (date, description, reference, money in/out or signed/single amount), date-format choice, and explicit confirm (`/api/bankrecon/import/inspect|sheet|preview|apply`, `windows/bankrecon.py`, `windows/app.py`, `windows/static/bankrecon.js`). Imported rows become external `bank_statement_lines` (uncleared evidence) only ╬ô├ç├╢ **nothing is posted to books and nothing is matched automatically**.
- **Duplicate-safe / review required:** possible duplicates vs existing lines for the selected cash/bank account (same/close date+amount+direction/description/reference) and repeated rows in file are flagged; warnings/possible duplicates require explicit review before import. Invalid/unmapped rows cannot be imported. No silent auto-deduplication, no auto-posting, no inferred matches. Import apply is replay-protected (`op_id`). Manual entry, matching, reverse/archive, reports, backup/merge preserved.
- **Tests (disposable data/ports only, never live data/signing key, never test_sync Relay):** unit `windows.tests.test_bankrecon` **8/8 OK** (preview/mapping/apply evidence-only, no journal/expense change, replay/idempotent, duplicate/possible/repeated/warning review, invalid/review-gated rejection, reviewed flagged import). Runbook step-2 Python suites (`test_easyaccounting test_accounting test_payables test_receivables test_credits test_cashbank test_bankrecon test_trialbalance test_profitloss test_balancesheet test_projectreport test_journalcorrection test_backend test_v23 test_register_edits test_template_durability test_kb22_rate_basis test_kb_discounts`, `windows/tests`, disposable): **152 tests, OK (skipped=4)**. Sync subset, no Relay (`test_sync.Sync test_sync.SyncReadFiles test_sync.SyncCommittedEdit test_sync.VoucherAuditOwnership`): **37 tests, 1 known runbook-documented error** (`test_amount_search_includes_phone_and_manual_rows_with_date_and_register_scope` ╬ô├Ñ├å `ModuleNotFoundError: No module named 'test_v24'`).
- **Edge e2e/regressions (each fresh empty disposable server, `QP_DISPOSABLE=1`, Edge/Playwright):** `e2e_bank_statement_import.cjs` **PASS** (preview/mapping, duplicate flags/review, evidence-only import with no register expense/journal change and uncleared lines, 1280x720 + 480px, light + dark). Regression `e2e_bankrecon.cjs`, `e2e_easyaccounting.cjs`, `e2e_accounting.cjs`, `e2e_windows_daily_integration.cjs` **PASS** (fresh disposable servers). Evidence: `windows/docs/ux-evidence/bank-statement-import/` (README + screenshots). Static: `py_compile windows/app.py windows/bankrecon.py`, `node --check windows/static/bankrecon.js windows/tests/e2e_bank_statement_import.cjs` OK.
- **Gates remaining:** commit/push/open stacked PR to `main` (unreleased). No release/build/sign/publish. 2.7.3 (Feature 1, draft PR #38, seq 30 planned, SHA `2DAC655A4DAF8AFE3664CCEBE5917E1B85247FA6C97471967D0334D283F531B8`, sandbox 2.7.2╬ô├Ñ├å2.7.3 PASS) still awaiting explicit owner **"Publish 2.7.3 to stable?"** before signing (recheck live feed/seq 29╬ô├Ñ├å30; carry Android 1.0.9 byte-for-byte).

## Windows Feature 2 - Receivable/payable aging and statements ╬ô├ç├╢ tested source, released in 2.7.3 (branch `codex/windows-aging-statements`) ╬ô├ç├╢ 2026-11-20

Built on `main` line (Windows 2.7.2, data format 12, schema unchanged), branched from `d4169f6` (Feature 1 / 2.7.3 candidate). Gap analysis reconciled before coding (`docs/ACCOUNTING_GAP_ANALYSIS.md`). No packaging/signing/publishing/merge/install; no live data touched.

- **What is added (additive, existing UI/UX/flows preserved, read-only/derived, no silent posting):** receivable aging (who owes) and payable aging (what is owed) computed from existing invoice/bill due dates in buckets **0-30 / 31-60 / 61-90 / 90+ days** (future-due treated as 0-30). **No due date** and **Needs review** are shown separately and never guessed into age buckets; paid/archived excluded from aging totals. Supplier/customer statements (Excel/PDF) reuse existing ledger exports (`accounting.export_ledger`/`party_ledger`) scoped to one register and one reviewed/linked party (no invented figures); unlinked names disclosed (statement not offered until linked to one party record). Simple aging summary and statement actions added to existing Payables/Receivables list dialogs in Quiet Precision style. `accounting.party_ledger` extended additively to accept optional `ledger_id` scoping; export separators in `_export_items`/`export_ledger` note fixed to ASCII-safe ` - `.
- **Code:** `windows/payables.py`, `windows/receivables.py`, `windows/accounting.py`, `windows/app.py`, `windows/static/payables.js`, `windows/static/receivables.js`, `windows/static/quiet_precision.css`. Static: `py_compile`/`node --check` OK.
- **Tests (disposable data only):** unit `test_payables` 10/10 and `test_receivables` 9/9 (incl. `test_aging_buckets_and_statement_export` each: correct bucketing by due date, future-due 0-30, no-due-date/needs_review separate and not aged, paid/archived excluded, ledger-scoped statement export for linked party and rejection for unknown/unlinked). Runbook step-2 Python suites (`test_easyaccounting test_accounting test_payables test_receivables test_credits test_cashbank test_bankrecon test_trialbalance test_profitloss test_balancesheet test_projectreport test_journalcorrection test_backend test_v23 test_register_edits test_template_durability test_kb22_rate_basis test_kb_discounts`, `windows/tests`, disposable `KHARCHABOOK_HOME`/ports): **150 tests, OK (skipped=4)**. Sync subset, no Relay (`test_sync.Sync test_sync.SyncReadFiles test_sync.SyncCommittedEdit test_sync.VoucherAuditOwnership`): **37 tests, 1 known runbook-documented error** (`test_amount_search...` -> `ModuleNotFoundError: No module named 'test_v24'`).
- **Edge e2e (each fresh empty disposable server, `QP_DISPOSABLE=1`):** `windows/tests/e2e_receivable_payable_aging_statements.cjs` **PASS** (aging totals/exclusions, needs-review/no-due separate, statement UI, no horizontal overflow at 480px). Regression `e2e_payables.cjs`, `e2e_receivables.cjs` (clean rerun), `e2e_easyaccounting.cjs`, `e2e_accounting.cjs`, `e2e_windows_daily_integration.cjs` **PASS** (fresh disposable servers). Evidence: `windows/docs/ux-evidence/receivable-payable-aging-statements/README.md` with screenshots 1280x720 + 480px, light + dark.
- **Gates remaining:** separate PR review/merge. No release/build/sign/publish done in this commit. 2.7.3 (Feature 1, draft PR #38, seq 30 planned, SHA `2DAC655A4DAF8AFE3664CCEBE5917E1B85247FA6C97471967D0334D283F531B8`, sandbox 2.7.2->2.7.3 PASS) still awaiting explicit owner **"Publish 2.7.3 to stable?"** before signing (recheck live feed/seq; carry Android 1.0.9 byte-for-byte). Feature 2 follows the same release cadence after every 1-2 finished features.

## Windows Feature 1 - Budget vs actual (by head, per register) ╬ô├ç├╢ tested source, released in 2.7.3 (branch `codex/windows-budget-vs-actual`) ╬ô├ç├╢ 2026-11-20

Built on `main` `f1c9d13` (Windows 2.7.2, data format 12, schema unchanged). Gap analysis reconciled before coding (`docs/ACCOUNTING_GAP_ANALYSIS.md`). No packaging/signing/publishing/merge/install; no live data touched.

- **What is added (additive, existing UI/UX/flows preserved):** head budgets per accounting head per register stored in `app_meta` as `head_budget:<ledger>` (whole-rupee int per account), separate from existing per-phase/total Project Budget (`plot_budget:*`/`plot_total_budget:*`/`plot_commitments:*`). Actuals come from the same ledger rows as Profit & Loss/Project Report (expense posting rows only; **plot acquisition 1200/`plot_acquisition` asset and unreviewed/unclassified rows excluded**, never guessed). Accounts Summary and Project Report show **Budget | Spent | Left | %** with plain colours; plain checks say e.g. "Material is 90% used" / "Material is over budget by Rs X" (Summary/Overview/checks). Optional period filter for budget-vs-actual (Summary/Project Report). Head budgets can be set for any register via additive register-menu "Head budgets" sheet; existing Project Budget sheet/phase/total/contractor flows unchanged. Backup **Merge** copies head budgets additively/idempotent per mapped ledger with History (`entity='head_budget'`, local preserved); Replace unchanged.
- **Code:** `windows/project_file.py`, `windows/easyaccounting.py`, `windows/app.py`, `windows/backup.py`, `windows/projectreport.py`, `windows/static/accounting.js`, `windows/static/app.js`, `windows/static/quiet_precision.css`. Static: `node --check` and `py_compile` OK.
- **Tests (disposable data only):** unit `test_easyaccounting` 16/16 and `test_projectreport` 11/11 (27 focused OK) covering per-head/per-register budgets, actuals excluding acquisition/unreviewed/unclassified, period filter, over/near checks, any-register set/clear, additive/idempotent backup Merge + History. Runbook step-2 Python suites (`test_easyaccounting test_accounting test_payables test_receivables test_credits test_cashbank test_bankrecon test_trialbalance test_profitloss test_balancesheet test_projectreport test_journalcorrection test_backend test_v23 test_register_edits test_template_durability test_kb22_rate_basis test_kb_discounts`, `windows/tests`, `PYTHONPATH=windows/tests;.`, disposable `KHARCHABOOK_HOME`/ports): **148 tests, OK (skipped=4)**. Sync subset, no Relay (`test_sync.Sync test_sync.SyncReadFiles test_sync.SyncCommittedEdit test_sync.VoucherAuditOwnership`): **37 tests, 1 known runbook-documented error** (`test_amount_search...` ╬ô├Ñ├å `ModuleNotFoundError: No module named 'test_v24'`).
- **Edge e2e (each fresh empty disposable server, `QP_DISPOSABLE=1`):** `windows/tests/e2e_budget_vs_actual.cjs` **PASS**; regression `e2e_easyaccounting.cjs` **PASS**, `e2e_windows_daily_integration.cjs` **PASS**, `e2e_accounting.cjs` **PASS** (clean rerun). Evidence: `windows/docs/ux-evidence/budget-vs-actual/README.md` with screenshots 1280x720 + 480px, light + dark.
- **Gates remaining:** separate PR review/merge, no release/build/sign/publish done (2.7.3 would require version bump, sandbox upgrade, full verification, and explicit owner "Publish 2.7.3 to stable?" before signing; Android 1.0.9 carried byte-for-byte).

## Windows 2.7.2 released ╬ô├ç├╢ 2026-11-20

Windows 2.7.2 (data format 12 unchanged) is published as the latest stable release in `KHARCHABOOK-LITE-UPDATES` (`windows-v2.7.2`, signed update **sequence 29**). Installer `KharchaBook-Lite-Setup-2.7.2.exe` SHA-256 `49aa1277f2e0615e1fccf82abc14b754af6da539170d784d0bb75e7a87d6e485`. Android 1.0.9 files carried over byte-for-byte. Source: `codex/windows-2.7.2-candidate` (PR #36, merged to `main`). Public verification: `packaging/verify_public_release.py` **PASS** (signature OK, sequence 29, 2.7.1 offered 2.7.2, Android files present). Live data not touched.

- **Task 1 (done, tested):** `windows/backup.py` `apply_merge` copies paid-from choices from `app_meta` during Merge (`register_paid_from:<register id>`, `expense_paid_from:<entry id>`), mapping incoming register/entry IDs via `lmap`/`expense_map` (same mapping as merged targets/supplier details). Local choices preserved when set (additive, no overwrite/inference); repeated merge adds nothing; Replace still works. `docs/ACCOUNTING_GAP_ANALYSIS.md` updated.
- **Task 2 (done, planning only):** `docs/QUICKBOOKS_GAP_LIST.md` added (exists/partial/missing + code evidence + suggested order fitting Rule 2). Nothing built from this list until owner picks.
- **Tests (disposable data):** Task-1 `test_easyaccounting.py` 12/12 OK. Runbook step-2 Python suites **143 OK (skipped 4)** (486s pre-bump, 509.6s bumped-state). Sync subset (no Relay) **37 tests, 1 known runbook-documented error** `test_amount_search_includes_phone_and_manual_rows_with_date_and_register_scope` ╬ô├Ñ├å `ModuleNotFoundError: No module named 'test_v24'`. Edge e2e (fresh empty servers): `e2e_easyaccounting.cjs` **PASS**, `e2e_windows_daily_integration.cjs` **PASS**, `e2e_accounting.cjs` **PASS** on clean rerun.
- **Build/Sandbox:** PyInstaller + NSIS OK. Sandbox upgrade **2.7.1╬ô├Ñ├å2.7.2** (schema 12, `J:\KharchaBook_Dev\QA\Windows-2.7.2-Candidate`) **PASS** (data/IDs/vouchers/timestamps/amounts/hashes, verified pre-upgrade backup & original rollback binary, Summary/paid-from/Overview, data format 12/TB/P&L/BS/journal, dialogs PASS).

## Windows easy accounting (unreleased, branch `claude/windows-easy-accounting`) ╬ô├ç├╢ 2026-11-20

Built on `main` (released 2.7.0). Adds a plain-language **Summary** tab that opens first, a health card that shows whether everything adds up and what needs a quick check, one-click suggested accounts, a Trial Balance that can include register entries (balanced, posts nothing) and plain names for the two review accounts. No schema change.

Tested on disposable data:
- `test_easyaccounting.py` 4/4, plus the accounting and core suites (135 tests; the known flaky CSRF test passed on rerun).
- `e2e_easyaccounting.cjs` and `e2e_accounting.cjs` pass in Edge.
- [Evidence](windows/docs/ux-evidence/windows-easy-accounting/README.md).

Part 2 adds "Paid from" (cash/bank) per register or per entry, a negative-cash question that asks for a starting balance, an Overview reminder and a help line under every tab. Tests: `test_easyaccounting.py` 9/9, accounting and core suites 140 OK, plus `e2e_easyaccounting.cjs`, `e2e_accounting.cjs` and `e2e_windows_daily_integration.cjs` PASS. Backup Merge of paid-from choices remains (see the gap analysis).

## Windows 2.7.0 released ╬ô├ç├╢ 2026-11-19/20

Windows 2.7.0 (accounting foundation, data format 5 ╬ô├Ñ├å 12) is published as the latest stable release in KHARCHABOOK-LITE-UPDATES, signed update sequence 27, Setup SHA-256 `c9534b3720d4e5cb75646fbaa36de194511791654bb7f2fe3666c242f9355f4f`. Source: branch `codex/windows-2.7.0-candidate`. Windows Sandbox upgrade from 2.6.13 passed on disposable data. The owner updated the installed app to 2.7.0; the owner approved all suggested category mappings, and P&L plus Project Report reconcile with register totals (plot purchase counted as an asset). Real-phone sync with 2.7.0 is still to be confirmed. Android 1.0.9 files are carried forward unchanged.

## Windows journal correction (schema 12 unchanged) ╬ô├ç├╢ tested source, unreleased

A separate J: worktree on `codex/windows-journal-correction` starts from the project-reporting head `3f09f5d`. It adds a Journal Corrections tab in the Accounting workspace plus a register-menu entry. The register lists every posted journal with its exact lines, source, date, register, party and review status, read from the journal source only. A reversal posts one compensating balanced journal with every original line's debit and credit swapped, marked for review with `reversal_of` set to the original and replay-protected by operation ID. The original journal and lines are untouched in append-only history, ledgers reconcile because both versions stay visible, a journal cannot be reversed twice or be a reversal itself, and no revenue, cash, capital or balancing figure is inferred or invented. No schema change was needed.

Before this batch, `docs/ACCOUNTING_GAP_ANALYSIS.md` was reconciled again: the project-reporting row was marked implemented and the generic-journal-correction gap and constraints were recorded.

Verification on disposable data: `test_journalcorrection.py` 11/11 plus the prior project-report 10/10, balance-sheet 10/10, P&L 6/6, trial-balance 5/5, accounting 7/7, payables 8/8, receivables 8/8, credits 6/6, cash/bank 5/5 and bank-reconciliation 6/6 (82 tests total), `py_compile`, seven `node --check` files and one installed-Edge workflow covering exact journal lines, an API reversal that returns the account ledger to zero, register-menu reachability, a sheet reversal with a required review reason, the second-reversal guard, no-register-change and a 480px narrow-window layout. [Screenshots and evidence](windows/docs/ux-evidence/windows-journal-correction/README.md).

Remaining gates: separate draft PR review (base `codex/windows-project-reporting`), no signed/package build, no populated disposable installed-app upgrade/rollback drill, no owner acceptance, no new version or sequence, no release publication, no production-data change and no Android work. Draft PRs #19/#20/#21/#22/#23/#24/#25/#26/#27/#28 stay separate and unmerged. Android acceptance remains with Kiro. This completes the audit-safe correction set; no further batch was started without owner direction.

## Windows project report (read-only, schema 12 unchanged) ╬ô├ç├╢ tested source, unreleased

A separate J: worktree on `codex/windows-project-reporting` starts from the balance-sheet head `2a26814`. It adds a read-only Project Report over the same account-ledger rows the P&L and balance sheet use, scoped to one register (plot or general): income from posted invoice journals, expenses from reviewed register classifications and posted bill journals, and outstanding contractor advances from the reviewed advances account, with per-account detail, line/review counts, a register selector and from/to date validation. Every figure reconciles with that project's account ledger; unreviewed classifications are disclosed, not guessed, and no cash, capital, revenue or balancing figure is inferred from expense-register totals. No schema change and no endpoint, screen or migration changes financial records.

Before this batch, `docs/ACCOUNTING_GAP_ANALYSIS.md` was reconciled again: the balance sheet row was marked implemented and the stale "no balance-sheet report exists" wording was corrected, and the project-reporting gap and constraints were recorded.

Verification on disposable data: `test_projectreport.py` 10/10, `test_balancesheet.py` 10/10, `test_profitloss.py` 6/6, `test_trialbalance.py` 5/5, `test_accounting.py` 7/7, `test_payables.py` 8/8, `test_receivables.py` 8/8, `test_credits.py` 6/6, `test_cashbank.py` 5/5, `test_bankrecon.py` 6/6 (71 tests total), `py_compile`, seven `node --check` files and one installed-Edge workflow covering project scoping, a register selector, register-menu reachability, no-register-change and a 480px narrow-window layout. [Screenshots and evidence](windows/docs/ux-evidence/windows-project-report/README.md).

Remaining gates: separate draft PR review (base `codex/windows-balance-sheet`), no signed/package build, no populated disposable installed-app upgrade/rollback drill, no owner acceptance, no new version or sequence, no release publication, no production-data change and no Android work. Draft PRs #19/#20/#21/#22/#23/#24/#25/#26/#27 stay separate and unmerged. Android acceptance remains with Kiro. This completes the read-only reporting set; no further batch was started without owner direction.

## Windows balance sheet (read-only, schema 12 unchanged) ╬ô├ç├╢ tested source, unreleased

A separate J: worktree on `codex/windows-balance-sheet` starts from the P&L head `ad87008`. It adds a read-only Balance Sheet report over the same account-ledger row source the account ledgers and the P&L use: assets, liabilities and equity as of a date, per-account detail with debit/credit and normal-balance-adjusted balances, section totals, a balance difference and review counts, with as-of-date validation. Retained earnings are cumulative reviewed income less expenses and tie to P&L net. The equation holds only because every posted journal and derived reviewed row balances ╬ô├ç├╢ no plug, cash, capital or balancing figure is inferred from expense-register totals; unreviewed classifications and the opening-balance offset are disclosed, not guessed. No schema change and no endpoint, screen or migration changes financial records.

Before this batch, `docs/ACCOUNTING_GAP_ANALYSIS.md` was reconciled again: the P&L row was marked implemented and the stale "no P&L report exists" wording was corrected, and the balance-sheet gap and constraints were recorded.

Verification on disposable data: `test_balancesheet.py` 10/10, `test_profitloss.py` 6/6, `test_trialbalance.py` 5/5, `test_accounting.py` 7/7, `test_payables.py` 8/8, `test_receivables.py` 8/8, `test_credits.py` 6/6, `test_cashbank.py` 5/5, `test_bankrecon.py` 6/6 (61 tests total), `py_compile`, seven `node --check` files and one installed-Edge workflow covering a balanced equation, retained earnings tied to P&L net, review disclosure, register-menu reachability, the as-of filter, no-register-change and a 480px narrow-window layout. [Screenshots and evidence](windows/docs/ux-evidence/windows-balance-sheet/README.md).

Remaining gates: separate draft PR review (base `codex/windows-profit-loss`), no signed/package build, no populated disposable installed-app upgrade/rollback drill, no owner acceptance, no new version or sequence, no release publication, no production-data change and no Android work. Draft PRs #19/#20/#21/#22/#23/#24/#25/#26 stay separate and unmerged. Android acceptance remains with Kiro. Next roadmap item after review is project reporting.

## Windows profit and loss (read-only, schema 12 unchanged) ╬ô├ç├╢ tested source, unreleased

A separate J: worktree on `codex/windows-profit-loss` starts from the trial-balance head `ef8368d`. It adds a read-only Profit & Loss report over the same account-ledger row source the account ledgers use: revenue and expense accounts by period, per-account detail with line and review counts, totals, net profit/loss, and disclosure of unclassified register lines. Revenue comes only from posted income journals (invoices less credit notes); expenses come from posted bill journals plus reviewed register classifications. No cash, capital, revenue or balancing figure is inferred from expense-register totals, and ambiguous classifications are disclosed rather than guessed. No schema change and no endpoint, screen or migration changes financial records.

Before this batch, `docs/ACCOUNTING_GAP_ANALYSIS.md` was reconciled again: the trial balance row is implemented from the prior branch, income accounts now have a real posting source (the old "no posting source yet" wording was stale and corrected), and registered expenses are classified to expense accounts only after review.

Verification on disposable data: `test_profitloss.py` 6/6, `test_trialbalance.py` 5/5, `test_accounting.py` 7/7, `test_payables.py` 8/8, `test_receivables.py` 8/8, `test_credits.py` 6/6, `test_cashbank.py` 5/5, `test_bankrecon.py` 6/6 (51 tests total), `py_compile`, seven `node --check` files and one installed-Edge workflow covering journal-sourced revenue, a reviewed expense, net profit, register-menu reachability, period filters, no-register-change and a 480px narrow-window layout. [Screenshots and evidence](windows/docs/ux-evidence/windows-profit-loss/README.md).

Remaining gates: separate draft PR review (base `codex/windows-trial-balance`), no signed/package build, no populated disposable installed-app upgrade/rollback drill, no owner acceptance, no new version or sequence, no release publication, no production-data change and no Android work. Draft PRs #19/#20/#21/#22/#23/#24/#25 stay separate and unmerged. Android acceptance remains with Kiro. Next roadmap item after review is the balance sheet.

## Windows trial balance (read-only, schema 12 unchanged) ╬ô├ç├╢ tested source, unreleased

A separate J: worktree on `codex/windows-trial-balance` starts from the bank-reconciliation head `bb18524`. It adds a read-only Trial Balance report over `journals`/`journal_lines`: per-account debit, credit, normal-balance-adjusted balance and line counts for a period, plus totals, difference, posting and review counts. No schema change, no migration, no expense-register totals and no inferred balancing figure; every account total is independently summed from the same journal lines that feed its account ledger.

Verification on disposable data: `test_trialbalance.py` 5/5, `test_accounting.py` 7/7, `test_payables.py` 8/8, `test_receivables.py` 8/8, `test_credits.py` 6/6, `test_cashbank.py` 5/5, `test_bankrecon.py` 6/6 (45 tests total), `py_compile`, seven `node --check` files and one installed-Edge workflow covering a balanced report from a transfer and a bill, the no-expense guarantee, date filters, register-menu reachability and a 480px narrow-window layout. [Screenshots and evidence](windows/docs/ux-evidence/windows-trial-balance/README.md).

Remaining gates: separate draft PR review (base `codex/windows-bank-reconciliation`), no signed/package build, no populated disposable installed-app upgrade/rollback drill, no owner acceptance, no new version or sequence, no release publication, no production-data change and no Android work. Draft PRs #19/#20/#21/#22/#23/#24 stay separate and unmerged. Android acceptance remains with Kiro.

## Windows bank reconciliation (schema 12) ╬ô├ç├╢ tested source, unreleased

A separate J: worktree on `codex/windows-bank-reconciliation` starts from the cash/bank head `5ce2599`. Additive schema 12 adds bank statement lines, reconciliation matches and replay operations without touching the Plot/General registers. A statement line is external evidence: recording it never posts a journal, changes a register expense or infers a cash movement. Clearing is an explicit, replay-protected match between one statement line and one reviewed journal line on an active cash/bank account, requiring the same amount and direction; a transfer is never silently reconciled.

A reversal returns the line to uncleared and keeps the match in history; a confirmed archive keeps the statement line's history. Retries replay stable operation IDs and corrections reverse instead of overwriting. The reconciliation report shows book and statement money in/out, cleared/uncleared counts and an unexplained difference. Backup Verify previews reconciliation counts; opt-in Replace/Merge counts added/already-here/conflict/unmatched and adds no duplicate events on a second restore.

Verification on disposable data: `test_bankrecon.py` 6/6, `test_accounting.py` 7/7, `test_payables.py` 8/8, `test_receivables.py` 8/8, `test_credits.py` 6/6, `test_cashbank.py` 5/5 (40 tests total), `py_compile`, six `node --check` files and one installed-Edge workflow covering statement capture, exact clearing, reverse, archive, no-expense guarantee, narrow-window reachability and opt-in Merge. A migration/rollback drill built a genuine schema-11 database (voucher `BR-MIG-11` Rs 2,400, a reviewed Rs 50,000 cash opening balance, two reviewed bank accounts and transfer `TR-BR-MIG` Rs 2,500), upgraded it to 12 with a verified pre-upgrade recovery point, confirmed the raw stored snapshot is still v11 with no reconciliation table and the original expense/transfer intact, and confirmed the restore path preserves history byte-for-byte. [Screenshots and evidence](windows/docs/ux-evidence/windows-bank-reconciliation/README.md).

Remaining gates: separate draft PR review (base `codex/windows-cash-bank-transfers`), no signed/package build, no populated disposable installed-app upgrade/rollback drill, no owner acceptance, no new version or sequence, no release publication, no production-data change and no Android work. Draft PRs #19/#20/#21/#22/#23 stay separate and unmerged. Android acceptance remains with Kiro.

## Windows cash/bank accounts and transfers (schema 11) ╬ô├ç├╢ tested source, unreleased

A separate J: worktree on `codex/windows-cash-bank-transfers` starts from the credits head `f38763e`. Additive schema 11 adds reviewed cash/bank accounts and transfers without touching the Plot/General registers. A cash/bank account is reviewed when an active asset posting account is selected; same-name accounts are never merged automatically. A transfer between two distinct reviewed accounts posts exactly one balanced journal ╬ô├ç├╢ debit to the destination, credit to the source ╬ô├ç├╢ and is counted once by stable operation ID and replay digest. No cash movement is inferred from expense-register totals, and every ledger reconciles with its journal source.

A reversing correction posts a compensating journal that restores both account balances; a confirmed archive keeps the full history. Retries replay original IDs, corrections reverse prior journals instead of overwriting them, and every journal balances. Backup Verify previews cash/bank counts; opt-in Replace/Merge copies stable IDs and digests, counts added/already-here/conflict/unmatched and adds no duplicate financial events on a second restore. The `needs_review` notice stays non-blocking.

Verification on disposable data: `test_cashbank.py` 5/5, `test_accounting.py` 7/7, `test_payables.py` 8/8, `test_receivables.py` 8/8, `test_credits.py` 6/6, `py_compile`, five `node --check` files, and one installed-Edge workflow covering a reviewed transfer, no-expense guarantee, reverse, archive, narrow-window reachability and opt-in Merge. A migration/rollback drill built a genuine schema-10 database (voucher `CB-MIG-10` Rs 2,400, a reviewed Rs 50,000 cash opening balance, invoice `INV-CB-MIG` Rs 8,000 with a Rs 2,000 receipt, and credit `CN-CB-MIG` Rs 1,000 leaving Rs 5,000 outstanding), upgraded it to 11 with a verified pre-upgrade recovery point, confirmed the raw stored snapshot is still v10 with no cash/bank table and the original expense intact, and confirmed the restore path preserves expense, receivables and credit history byte-for-byte. [Screenshots and evidence](windows/docs/ux-evidence/windows-cash-bank-transfers/README.md).

Remaining gates: separate draft PR review (base `codex/windows-credits`), no signed/package build, no populated disposable installed-app upgrade/rollback drill, no owner acceptance, no new version or sequence, no release publication, no production-data change and no Android work. Draft PRs #19/#20/#21/#22 stay separate and unmerged. Android acceptance remains with Kiro.

## Windows customer credit notes (schema 10) ╬ô├ç├╢ tested source, unreleased

A separate J: worktree on `codex/windows-credits` starts from the receivables head `3785f8f`. Additive schema 10 adds explicit customer credit notes without touching the Plot/General registers. A credit reduces what a customer owes against a reviewed income account: it debits income and credits Accounts Receivable, with no cash/bank line. Revenue is never inferred from expense-register totals, and a credit cannot be applied beyond an invoice's outstanding balance. Allocations must add up to the credit amount, and a later receipt is limited to the credit-adjusted outstanding.

A reversing correction posts a compensating journal and releases the allocations; a confirmed archive keeps the full history. Retries replay original IDs, corrections reverse prior journals instead of overwriting them, and every journal balances. Backup Verify previews credit notes; opt-in Replace/Merge copies stable IDs and digests, counts added/already-here/conflicts and adds no duplicate financial events on a second restore. Credit rows and their reversals appear in the party ledger with their register and posting-account context. The `needs_review` notice stays non-blocking.

Verification on disposable data: `test_credits.py` 6/6, `test_accounting.py` 7/7, `test_payables.py` 8/8, `test_receivables.py` 8/8, `py_compile`, five `node --check` files, and one installed-Edge workflow covering invoice allocation, no-expense guarantee, reverse, archive, narrow-window reachability and opt-in Merge. A migration/rollback drill built a genuine schema-9 database (voucher `CR-MIG-9` Rs 2,400, a reviewed Rs 50,000 cash opening balance, invoice `INV-CR-MIG` Rs 8,000 with a Rs 2,000 deposit receipt), upgraded it to 10 with a verified pre-upgrade recovery point, confirmed the raw stored snapshot is still v9 with no credit table and the original expense intact, and confirmed the restore path preserves the expense and receivables history byte-for-byte. [Screenshots and evidence](windows/docs/ux-evidence/windows-credits/README.md).

Remaining gates: separate draft PR review (base `codex/windows-receivables`), no signed/package build, no populated disposable installed-app upgrade/rollback drill, no owner acceptance, no new version or sequence, no release publication, no production-data change and no Android work. Draft PRs #19/#20/#21 stay separate and unmerged. Android acceptance remains with Kiro.

## Windows customer invoices and receipts (schema 9) ╬ô├ç├╢ tested source, unreleased

A separate J: worktree on `codex/windows-receivables` starts from the opening-balances head `fe49ee2`. Additive schema 9 adds explicit customer invoices, receipts, refunds and reversible receipt-link corrections without touching the Plot/General registers. A customer invoice records what a customer owes and posts one receivable debit against a reviewed income credit; revenue is recognised only from the invoice document, never inferred from expense totals. A receipt reduces the receivable against a reviewed deposit account; a blank account stays explicitly unresolved and is never assumed to be Cash. A refund reverses the receipt direction. Every event posts balanced journals with stable identity and op-ID replay, and corrections reverse prior journals instead of overwriting history.

Invoice edits use revision checks, a mistaken receipt link can be corrected while keeping the receipt in history, and archive requires confirmation and keeps receipt history. Backup Verify previews receivables; opt-in Replace/Merge copies stable IDs and digests, counts added/already-here/conflicts and adds no duplicate financial events on a second restore. After each posting the disposable Edge workflow asserted the register's expenses were byte-for-byte identical to the pre-change snapshot.

Verification on disposable data: `test_receivables.py` 8/8, `test_accounting.py` 7/7, `test_payables.py` 8/8, `py_compile`, four `node --check` files, and one installed-Edge workflow covering an unpaid invoice, partial then final receipts, invoice edit, reversing refund, link correction, narrow-window reachability and opt-in Merge. A migration/rollback drill built a genuine schema-8 database (voucher `RC-MIG-8` Rs 2,400 and a reviewed Rs 50,000 cash opening balance), upgraded it to 9 with a verified pre-upgrade recovery point, confirmed the raw stored snapshot is still v8 with no receivables table and the original expense intact, and confirmed the restore path preserves that expense byte-for-byte. [Screenshots and evidence](windows/docs/ux-evidence/windows-receivables/README.md).

The review flag is a non-blocking notice: with reviewed income and a reviewed party an invoice clears `needs_review`, and the invoice/receipt UI keeps Record receipt, Edit and Reverse available while still showing the notice. This matches the backend and the earlier decision that `needs_review` does not block settle/edit/archive.

Remaining gates: separate draft PR review (base `codex/windows-opening-balances`), no signed/package build, no populated disposable installed-app upgrade/rollback drill, no owner acceptance, no new version or sequence, no release publication, no production-data change and no Android work. The published 2.6.14 release, draft PRs #19/#20 and other drafts stay separate. Android acceptance remains with Kiro.

## Windows reviewed opening balances (schema 8) ╬ô├ç├╢ tested source, unreleased

A separate J: worktree on `codex/windows-opening-balances` starts from the accounting head `81f2c47`. The additive schema 8 migration installs a reviewed opening-balance table and a visible `Opening Balance Offset (reviewed)` account without rewriting any register row, voucher, timestamp, balance or receipt. An account opening balance carries an effective date, debit/credit side, amount, review note, reviewer and stable revision. Saving posts exactly one balanced journal against the dedicated counterpart; nothing is inferred from expense-register totals and no cash, capital or balancing entry is invented. A correction reverses the earlier review journal and keeps it in history, and Save is idempotent by operation ID. Backup Verify previews opening balances; opt-in Replace/Merge copies their stable IDs and adds no duplicate journals on a second restore.

The Quiet Precision Accounts workspace gains an Opening Balances section with visible Save/Cancel, bounded scrolling, focus handling and light/dark support. The account ledger shows a reviewed balance as brought-forward for periods after its effective date, and it reconciles with its journal source.

Verification on disposable data: `test_accounting.py` 7/7, `test_payables.py` 8/8, `py_compile`, four `node --check` files, and one installed-Edge workflow covering a review, correction to revision #2, ledger brought-forward and reviewed Merge. A migration/rollback drill built a genuine schema-7 database, upgraded it to 8 with a verified pre-upgrade `.kbackup`, confirmed the raw stored snapshot is still v7 with the original `BK-MIG-7` Rs 2,200 expense, and confirmed the restore path preserves that expense byte-for-byte. The durable repo test also proves the upgrade aborts on backup failure and leaves v7 intact. [Screenshots and evidence](windows/docs/ux-evidence/windows-opening-balances/README.md).

Remaining gates: separate draft PR review, no signed/package build, no populated disposable installed-app upgrade/rollback drill, no owner acceptance, no new version or sequence, no release publication, no production-data change and no Android work. The published 2.6.14 release, schema-7 draft PR #19 and other drafts stay separate.

## Windows accounting, account ledgers and party ledgers ╬ô├ç├╢ tested source, unreleased

A separate J: worktree on `codex/windows-accounting-ledgers` starts from the payables head `aaf3683`. Additive schema 7 installs 30 stable default accounts, a party master, reviewed mapping tables, replay-protected accounting operations and balanced journals while leaving `ledgers`, original receipts and all historical financial values untouched. Every account can be opened, including inactive and no-activity accounts; a rename keeps its ID and code, a used code is never reused, and a referenced account can only be deactivated. Posting accounts and grouping accounts are visibly distinct.

Account ledgers show brought-forward, date, voucher, register, party, debit, credit, running balance, period totals and derived/unposted state. Each row links back to the original register entry or receipt where available, and Excel/PDF reuse the existing exporters. Party ledgers keep bills, payments, refunds, advances and reversals separate with their register and posting-account breakdown and a running outstanding balance. Free-text party names and saved categories stay as proposals until saved in Mapping Review; no party attaches to a financial event from a name match alone. A paid payable never recreates an expense, and link edits/unlinks post compensating balanced entries rather than deleting history.

The Windows workspace uses the existing Quiet Precision shell: sidebar and Project Tools entries, tabbed sections, visible Save/Cancel, bounded scrolling dialogs, focus/Escape handling, 480 px containment and light/dark styling. New expenses, bills and payments can select a reviewed party or posting source; blank sources remain unresolved for review. Backup Verify previews accounting records; Replace and Merge require the explicit accounting opt-in, preserve stable IDs and original receipt bytes, count already-present records and conflicts, and add no duplicate financial events on a second Merge. Remote phone sessions see a host-only message and cannot call the local-only accounting APIs.

Verification on disposable data: `test_accounting.py` 5/5 twice, `test_payables.py` 8/8, `py_compile`, four `node --check` files, and one installed-Edge workflow covering stable codes/rename/inactive, mapping review, ledger filters/export, dark mode, party master, payment source selector, party ledger, reviewed Merge, keyboard dismissal and narrow-window reachability. [Screenshots and evidence](windows/docs/ux-evidence/windows-accounting-ledgers/README.md). One intermittent category-proposal race found during the run was hardened with conflict-safe inserts and both follow-up runs passed. The full historical suite was not repeated for the UI-only follow-ups.

Remaining gates: separate draft PR review, no signed/package build yet, no populated disposable installed-app upgrade/rollback drill, no owner acceptance, no new version or sequence, no release publication, no production-data change and no Android work. The published 2.6.14 release and existing drafts stay separate.

## Windows Payables UI, payment corrections and Merge ╬ô├ç├╢ tested source

Windows now exposes Payables from the register menu. The bill carries a supplier or contractor, invoice/reference/due dates, an optional contractor agreement, and an unpaid, partial, paid, archived or review state. The detail opens the existing voucher/receipt preview, supports linking or posting one payment, lets the user reverse a named payment, and keeps audit history when a mistaken link is removed. Editing cannot reduce the bill below applied funds and cannot overwrite a newer revision. Archive requires explicit confirmation and rejects current applied funds or unresolved payment changes.

Backup Replace restores the payable tables and retry identities. Merge previews payable and active link counts and requires opt-in. The transaction adds only complete eligible bills after ledger and expense reconciliation. It keeps current bill revisions unchanged and leaves a bill with an unmatched active expense in the backup. Matching imports retain original audit values and operation identity and report added, already-present, conflicting and unmatched bills. The test also changed a payment locally before Merge and verified that the incoming bill was skipped without rewriting the local payment.

Eight payable backend tests passed. The follow-up unmatched payment case, template restore and receipt Merge checks also passed. The disposable Edge workflow exercised bill creation, a linked expense, a separately posted payment, original entry preview, due-date edit, reversal, payment-link correction, archive rejection, keyboard dismissal, 480 px primary-action visibility and opt-in backup Merge. Focused corrections followed visual and interactive checks. Payment history shows each signed amount once, and rejected archive returns focus inside the dialog for Escape. Linking an existing payment refreshes the bill directly, without waiting for a full register redraw. [Windows screenshot](docs/ux-evidence/windows-payables/payable-partial.png).

Evidence logs: J:/kb-windows-combined/payables-qa/merge-final.log, merge-regressions.log and edge-qa-5/combined.log. The combined package has yet to be built and checked on a populated disposable installation. Signed upgrade and safe rollback require their own acceptance. The current published 2.6.14 release and Android remain outside this draft.

## Windows Payables backend ╬ô├ç├╢ tested, unreleased

The separate codex/windows-payables branch starts from the combined Windows draft in PR #17. Desktop API support now records an unpaid supplier or contractor bill with invoice and due dates independently of posted expenses. It can link an existing same-register payment, post one new expense through existing duplicate review, or link an adjustment to reverse a specified payment. One transaction records the expense if needed, settlement, append-only audit and retry receipt. A retry returns the original IDs. Changed or missing linked entries put affected bills into review.

The additive schema 6 migration uses the existing complete verified pre-migration backup flow. The test stops upgrade if backup fails, then confirms the successful migration preserves the old ledger, original voucher and receipt bytes. Encrypted Replace restored the bill, linked expense and operation identity. The 11 focused tests also cover simultaneous final payments, key reuse with a changed request, amount reconciliation, encrypted template backup and existing discounts/contractor behavior. Logs are on J: under kb-windows-combined/payables-qa.

The work remains unreleased. Payable Merge preview/import, bill editing, payment correction, archive and visible Windows controls remain open. Plan for rollback to a verified pre-migration snapshot because Windows 2.6.14 cannot open schema 6 directly. Never overwrite the upgraded books with that snapshot automatically. The published version, signers, sync and Android source are unchanged. See the [acceptance checklist](windows/docs/PAYABLES_ACCEPTANCE.md).

## Combined Windows daily workflow ╬ô├ç├╢ verified source, unreleased

The integration targets Windows Quiet Precision PR #10 at 55958ead91081188ad36c5d5e224b559eea78af7. It applies the code from Expense Templates #11 before the dependent template backup PR #16. It also includes Saved Filters #13, Supplier History #14 and the separately tracked sync fix #15. Checkpoint-only documentation stays in the original drafts. This branch keeps the existing release version, updater and schema.

On the combined worktree, Microsoft Edge exercised one connected flow. A named voucher filter stayed scoped to its register. A template supplied quantity/rate basis, discount and supplier without posting or copying a voucher or receipt. One explicit Save posted Rs 900 on V18 with a new receipt. Saved filter reload selected that row. Supplier History showed the whole register's supplier activity even with the filter active. Entry Preview opened the right receipt, and returning left the filter in place. Backup Verify passed. The original entry, vouchers, receipt SHA-256 and General register were preserved. [Combined Edge screenshot](docs/ux-evidence/windows-daily-workflow-integration/combined-supplier-history.png).

Eight focused Python tests passed for encrypted template restore, Merge safeguards, stale/unauthorized template writes, 200-operation sync with replay and recovery, partial-operation and batch rollback, receipt byte verification, and safe resend after a restore. The combined disposable run took 339 ms to pull 5,000 entries and 1,064 ms for the 200-operation push with replay and recovery. No new signing or package-level acceptance was performed on the combined branch. Individual PRs' package evidence stays separate.

Logs and runner: J:/kb-windows-combined/edge-qa-2/combined.log, J:/kb-windows-combined/focused-backend.log and windows/tests/e2e_windows_daily_integration.cjs. The first smoke run reached Receipt Viewer, then the assertion matched its toolbar SVGs along with the receipt image. The rerun targeted the image by the original filename. No application change was required for this.

Saved Filters are per browser profile. Expense Templates are included in verified book backups. Supplier History is read-only. Existing Contractor Agreements already show linked payments, advances and outstanding amounts. Standalone unpaid supplier/contractor bills and auditable partial payments remain the next separate Windows scope. Android acceptance and Android-specific changes are assigned to Kiro.

## Windows 2.6.14 ╬ô├ç├╢ signed and published

Frozen source `b9e555af66e78533127c4c9d0f54540da735a0bd`, Windows sequence 26. [GitHub Latest](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/windows-v2.6.14) publishes Setup SHA-256 `3c7662e40863677a41bb15be94439dd328b4d279643ab6baa8001a47f6a3402f` plus exact unchanged Android 1.0.9 / build 109 / sequence 10 assets.

The disposable Settings upgrade 2.6.13 -> 2.6.14 passed with the real signed folder feed, Install and restart. It preserved the original database path, IDs, vouchers, creation timestamps, amounts, Rs 11,050 balance, receipt/document bytes, settings and manual backup. The pre-update backup verified. The restarted app reported up to date. The separately installed candidate passed all eight scroll interactions.

The anonymous Latest endpoint returned all seven public assets with exact matching SHA-256. The Windows HTTPS provider discovered sequence 26, the trusted verifier and signed metadata selected 2.6.14 for 2.6.13, and Android's unchanged signed feed offers build 109 to build 108. Both current versions select no update. Disposable install and hosted verification are separate tests. The initial network reset and Android timeouts were recovered with validated HTTPS downloads and resume.

Evidence and hashes: `J:/kb2614-candidate/anonymous-hosted-proof.json`, `J:/kb2614-candidate/signed-test/candidate.stdout`, and `J:/kb2614-candidate/five-file-review-hashes.json`. Five verified files are privately staged in `J:/kb2614-candidate/verified-five-file-stage`. The permanent delivery folder still requires a separate replacement decision. No owner Windows installation was changed. The owner confirmed scrolling in Supporting Documents, Project File, Construction Schedule and Contractor Agreements on Windows 2.6.14. Actual 150% Windows display scaling and remaining Android acceptance are open.

The published Windows executable passed three timed New Expense trials in Microsoft Edge at 1280 x 720 on disposable books. Clicking Add, typing the description and amount, attaching a known PNG through Edge's file chooser, saving and seeing the row took 5.39, 3.43 and 3.97 seconds. Save to visible confirmation took 2.96, 1.38 and 1.39 seconds. The three amounts were Rs 125, Rs 270 and Rs 420, and the final balance was Rs 1,315 from a Rs 500 opening. Every receipt downloaded with the original SHA-256. These are automated timings and exclude human file selection time. An owner-timed trial and actual 150% Windows scaling remain pending. See [the expense and receipt screenshot](docs/ux-evidence/windows-quiet-precision-integration/timed-entry-draft.png) and J:/kb-win-entry-timing/proof.json.

## Windows 2.6.14 ╬ô├ç├╢ unsigned candidate verified

Candidate Setup `J:/kb2614-candidate/KharchaBook-Lite-Setup-2.6.14-unsigned.exe`, SHA-256 `3c7662e40863677a41bb15be94439dd328b4d279643ab6baa8001a47f6a3402f`. The installer was built from `eb47d0210773aae263ef1f54f20c246ac3584261` with 2.6.14 app, NSIS and EXE metadata. This checkpoint records those exact version files.

In network-disabled Windows Sandbox, the actual unsigned Setup upgraded a disposable, populated 2.6.13 installation. It retained the database path, ledger and entry IDs, timestamps, voucher V8, both entries, Rs 11,050 closing balance, linked receipt and independent supporting document SHA-256 values. It produced a verified two-entry pre-upgrade backup and retained the old rollback executable. All eight wheel/keyboard/reachability cases passed against the newly installed app. Logs and screenshots are in `J:/kb2614-candidate/sandbox-evidence`. This was a Setup upgrade. The signed Settings upgrade remains pending.

In the separate fast-entry benchmark, three General Quick Entry runs took 2.596╬ô├ç├┤3.785 seconds. Three Plot Add Expense runs with a supplied local receipt took 4.728╬ô├ç├┤5.208 seconds. All six rows appeared once, and the Plot receipt bytes matched on download. `J:/kb2613-timing/timing.json` records the 110 ms input pacing and synthetic balances. The automated benchmark excludes human decision and OS file-search time. Owner timing and actual 150% Windows scaling remain open.

Published 2.6.13 / sequence 25 and Android 1.0.9 / sequence 10 remain in place. The 2.6.14 candidate is unsigned. Signing sequence is unassigned pending the authorized final issuance check. No host Windows app or financial data was modified.

## Windows project dialogs ╬ô├ç├╢ scroll fix verified in disposable preview

Owner reported clipping in Supporting Documents, Project File, Construction Schedule and Contractor Agreements. In the unmodified 2.6.13 package, all eight dialog/viewport cases missed their lower actions. The outer dialogs clipped overflow without bounded scrolling content. Project File's grid also compressed sections that clip their own overflow when the body shrank.

The preview reuses the 2.6.13 executable with four changed frontend assets. All eight focused cases passed at 1280x720 light and 1024x600 dark: mouse wheel, keyboard Home/Page Down, visible header/footer Close and the lower form control. Ledger items, voucher and total matched before/after. Entry Preview and General Expense, plus project budget, linked contractor advance, milestone/progress photo and independent document SHA-256 checks passed in the same preview.

Evidence is in `J:/kb2613-scroll-check` (before.log, fixed.log, expense-regression.log, tools-regression.log, before-images and fixed-images). This is source and disposable preview verification. Published 2.6.13 remains the baseline, and a separately versioned signed update and owner confirmation are pending. Actual 150% Windows scaling is a separate check.

## Stable shared feed ╬ô├ç├╢ Android 1.0.9 and Windows 2.6.13

The owner reported the Vivo post-update checks were okay after manually installing the exact 1.0.9 build 109 APK. The already issued Android sequence 10 was promoted to the [shared GitHub Latest release](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/android-v1.0.9) alongside the exact Windows 2.6.13 sequence-25 assets. Older versioned releases and manual downloads remain available.

Anonymous checks through the existing repository address used both applications' update verifiers. Android 1.0.8 selected 1.0.9 and downloaded the matching signed APK. Android 1.0.9 reported up to date. Windows 2.6.12 selected 2.6.13 and downloaded the matching Setup. Windows 2.6.13 reported up to date. Neither payload nor signed manifest changed during promotion. Evidence is on J: under Android-Live-109-Verif/public-testing.

## Windows 2.6.13 stable ╬ô├ç├╢ signed delivery

[Windows 2.6.13](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/windows-v2.6.13) is public Latest, signed sequence 25. Frozen build commit `feae9fdfb48537c0c40ea857af6094213d66a1fa`. Setup SHA-256 `96dd719e1e837b9d5bf207e30540bf62b09fbdebec56deb816bbf4a775f3f858`.

The final package passed daily entry, Save & New, Undo, receipt-byte integrity, voucher handling, dialog scrolling, all eight Settings tabs, Back Up Now, Verify, Merge and Replace. On the prior identical report implementation, the Excel and PDF fixtures both reconciled Rs 450,012,498 brought forward plus Rs 144,900 net to Rs 450,157,398. The signed Settings upgrade ran from 2.6.12 to 2.6.13 in Windows Sandbox. It preserved the original test database, vouchers, timestamps, totals, document and receipt bytes, settings and verified backups.

The exact Latest feed was anonymously verified for Windows Setup and unchanged Android 1.0.8, build 108, sequence 9. A packaged Windows 2.6.10 client on the Windows host also verified the public HTTPS discovery and download of 2.6.12. The network-enabled Sandbox encountered a certificate-trust failure, so the actual 2.6.13 installation test used the signed folder and the public HTTPS checks ran separately.

Release artifacts, issuance and evidence are under `J:/KharchaBook_Dev/release-2.6.13`. Keep the signed offline ZIP private because it carries historical releases. 2.6.12 remains available for recovery. The next Android package is a separate gate.

## Windows-first acceptance ╬ô├ç├╢ 2026-11-16

The exact public Windows 2.6.12 sequence-24 Setup payload passed the duplicate, receipt-viewer, filtered Excel/PDF and Project Tools workflows. Project Tools covered Needs Attention, budgets, contractor advances, construction progress photos and independent supporting documents. The signed 2.6.11 ╬ô├Ñ├å 2.6.12 Settings upgrade and both hosted feed hashes were already verified.

The packaged daily-entry run reproduced a notification blocking the Cancel click after Save & New. Notification text is now pointer-transparent. The Undo button still handles clicks. The focused retest passed Save & New, receipt byte verification, voucher isolation, deletion Undo and Quick Entry. Backup Verify, Merge and Replace passed on short disposable J: paths, preserving rows, totals, vouchers, timestamps and both attachment hashes. All eight Settings sections and reduced browser viewport checks passed.

Limitations: the first disposable backup run exceeded the Windows legacy path limit in its deeply nested fixture, which caused missing attachment objects and verification errors. The short-path fixture keeps required files under that limit. The network-enabled Sandbox rejected the host network's TLS certificate chain, so the signed Settings upgrade and public HTTPS evidence are recorded separately. Trust checks were retained.

# KharchaBook development progress

## Windows 2.6.12 candidate ╬ô├ç├╢ dialog scrolling

The owner reproduced clipping in Entry Preview and the General Expense form in published 2.6.10. In the exact 2.6.10 package, both dialog bodies returned zero mouse-wheel scroll at 1280Γö£├╣720 and 1024Γö£├╣600. The dialog layout now keeps the heading and actions visible and scrolls the body. Entry Preview can also scroll by keyboard. General Expense retains its gross amount, discount, category, date, voucher, supplier and receipt controls.

The focused regression passed at both sizes in a disposable copy of the packaged app with the corrected assets. Save, Cancel and Close remained reachable. The ledger was unchanged through preview and form cancellation. [Before and after](docs/ux-evidence/windows-dialog-scroll). Full 2.6.12 Setup and signed Settings upgrade verification are separate from this result.

## Windows unsigned 2.6.10 candidate ╬ô├ç├╢ 2026-11-16

Built the unsigned Setup from reviewed commit `8e5bce4`, with a staging-only version change in app, executable resource and NSIS metadata. J: holds the build and test output under `Windows-Quiet-Precision-Integration/next-unsigned-8e5bce4`. Setup SHA-256 `a8078cf6e6f381c7970ba6930a854d6d235a3ee6bfada1e5d4c1ce95cafc72f7`.

**Disposable Windows Sandbox: PASS.** Installed 2.6.10 Setup over a populated 2.6.9 installation. Verified the same SQLite path, two original transactions, register identities, vouchers, timestamps, Rs 11,050 closing balance in the Plot register, correct General register balance, original receipt and document SHA-256, preferences and backup settings. The prior manual backup was unchanged and verified. The setup-specific pre-upgrade backup verified with both transactions. The initial harness mistakenly expected the direct Setup backup in the signed updater's backup list. The corrected check verified the actual setup backup on disk using the app's backup verifier. No application changes were needed for that correction.

The focused privacy inspection unpacked the exact unsigned installer and byte-compared 113 installed payload files against its frozen build. It inventoried 230 NSIS files and inspected 17 embedded first-party Python modules for known private fixtures, database payloads and signing material. The scan passed. The local 2.6.9 sequence-20 baseline signature and Setup SHA-256 verified, and the updater orders 2.6.10 above 2.6.9.

The signed Settings upgrade fixture is prepared at `next-unsigned-8e5bce4/settings-signed-prepared` on J:. Both scripts passed syntax checks. The offline Windows Sandbox recipe reuses the populated synthetic 2.6.9 baseline and checks real Settings detection, download, install, restart, data integrity, verified backups and up-to-date behavior. It has not been run against a signed 2.6.10 payload.

Replaced a historical transfer/export test fixture and project-context example with synthetic names, amounts and branding. The test changes are outside the Setup payload and do not require rebuilding the reviewed installer. Of six affected disposable tests, five passed and the V1 exact-export comparison skipped because KB_V1_APP was not configured. Existing Git history was preserved.

Settings signed upgrade, full issuance verification and publication remain open. No new sequence was issued. The production installation and approved release files were outside the test.

## Windows Quiet Precision integration ╬ô├ç├╢ 2026-11-15

The Windows review branch applies the UI from drafts #6 and #7 to the published 2.6.9 source, preserving today's net spending, register balances, supplier lookup, voucher response protection, Save & New and shared Undo. The existing Dashboard, Register, Add/Edit, Entry Preview, Reports, Settings, Budget, Contractors, Schedule and Project File are styled together. Needs Attention now opens the correct entry and focuses Add Receipt from its own screen. The receipt controls in Add/Edit are keyboard buttons near amount and category.

The source app passed the focused Windows daily-entry workflows and 18 viewport/financial assertions. Filtered Excel and PDF used identical dates and kept the ledger unchanged. All eight Settings sections, Back Up Now, Verify, Merge and Replace passed with original ledger and entry IDs, vouchers, timestamps, totals, and both attachment hashes. Project-tool checks exercised contractor advance linking, budget values, a month-only milestone and a progress photo, and independent document upload without an expense or byte changes.

[Matched 1280 Γö£├╣ 800 light/dark evidence for 11 screens](docs/ux-evidence/windows-quiet-precision-integration/README.md) records the real local Windows application served from source. The candidate checks Settings text contrast in both system themes. A broader native DPI and signed upgrade check for the new candidate remains open.

The unsigned packaged Windows EXE also passed the six focused daily workflows and a restart on a new isolated database. It retained the database path, original IDs, amounts, vouchers, creation timestamps and exact receipt SHA-256. The packaged web assets matched the reviewed files. Executable SHA-256 is `7ff5856c8d696344d6f556f3c7a834246d3dc90251ef7e9ee2d77ac0b6d5a490`. An initial packaged test timed out while waiting for the file chooser. The same binary passed after sending Enter through the focused button locator. No production update was issued.

Receipt viewer follow-up passed on the source app and the refreshed unsigned portable package. Enter opened the replacement picker, invalid files were refused, and the bytes sent by the picker matched the stored replacement byte for byte. Keep canceled removal, an injected server refusal left the receipt visible and attached, and a successful removal preserved the ledger rows and totals. [Viewer before and after](docs/ux-evidence/windows-quiet-precision-integration/README.md).

The refreshed package passed the before-save duplicate review. The warning showed voucher V41 and Rs 25,000, Cancel retained the typed draft and existing ledger, and Save anyway posted exactly one deliberate repeat under V41 while retaining the original entry. The disposable closing total was Rs 55,000.

## Windows expense entry supplier picker

Source work on `codex/windows-expense-supplier-picker`. Add/Edit Expense now loads supplier choices from the selected register when the optional section opens. It groups identical supplier details, keeps distinct contacts and locations available, and leaves typed fields alone when changing registers. The form can still accept manual supplier details if the history is unavailable.

Save & New now clears supplier fields and resets Adjustment to Expense for the next entry. Newly saved supplier details remain available through the picker for deliberate reuse. The Next field Enter preference advances through supplier inputs and then focuses Save instead of returning to Description.

Voucher metadata and Quick Entry save responses are scoped to the register and form that requested them. Switching registers removes the previous automatic voucher and hides its suggestion buttons while the current register loads. A voucher typed or explicitly selected by the user stays available for review.

Single-entry deletion now uses the existing Undo window whether it starts in the register or the Edit Expense form. A failed delete request restores the row if it is still in its visible register. The existing Recently Deleted history still handles recovery once the deletion is committed.

The Windows Dashboard shows net expenses dated today using the same signed amounts as the monthly figures. Register balances appear next to net spending where they differ. This is read-only and adds no database migration.

Windows 2.6.9 passed five focused disposable browser workflows against both source and the exact packaged candidate. The checks covered today's total and balance, register-specific suppliers and Save & New, delayed voucher suggestions, Undo and failed-delete recovery, and Quick Entry completion after switching registers.

Windows 2.6.9 sequence 20 was signed and [published as Latest stable](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases/tag/windows-v2.6.9) on 2026-11-15. The populated 2.6.8 ╬ô├Ñ├å 2.6.9 Settings upgrade passed in Windows Sandbox, including restart, original database path, two unchanged expense rows, Rs 11,050 closing balance, receipt and Supporting Document SHA-256, verified backups and the up-to-date response. Frozen build source is `dc055a40f93f6348203d0e6d63bb8bef43438d51`.

The public feed passed anonymous Windows discovery, manifest/signature verification, full installer SHA-256 verification and the current-version check. Android 1.0.8 build 108 sequence 9 stayed on the shared feed with matching signed metadata and APK bytes. Live installations and the approved local final folder remain unchanged.

## Windows native backup folder picker acceptance

Gate C passed in the packaged Windows 2.6.8 app using its actual native dialog and a disposable database. Folder A saved and persisted, Cancel left Folder A unchanged, and Folder B saved and persisted. The parity matrix now records 127 direct passes, 2 equivalent controls, 0 failures and 480 not individually verified. All four Windows release-critical gates pass. Windows-only GO for release-candidate preparation. [Picker evidence and screenshot hashes](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#actual-windows-folder-picker-acceptance).

Actual 125% Windows display scaling passed for Dashboard, Register, Add/Edit Expense, Backup Settings and the native folder picker. Save and Cancel were visible and unobstructed, and the synthetic ledger stayed identical. Actual 150% and native Android verification remain open. [125% evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#actual-windows-125-display-scaling).

The packaged Project Tools delete confirmation and Recently Deleted register restore passed on synthetic data. Close and Cancel made no delete request. Confirm and Restore preserved both entries, the balance, original IDs, vouchers, timestamps and both attachment hashes. Latest parity counts are 130 PASS, 2 equivalent, 0 FAIL and 477 not individually verified. [Register recovery evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md#project-tools-register-deletion-and-recovery).

## Quiet Precision Android register refinement ╬ô├ç├╢ 2026-11-15

Grouped the always-visible **Sort by** and **Entry creation date** controls into a compact register toolbar. Labels and selectors align in two clear rows, reducing vertical clutter while keeping every choice immediately visible. Search, sorting and date-filter handlers are unchanged. Rebuilt the local Android web bundle from source; no APK was built.

Verification: `npm ci` from the locked Android dependencies, `npm run bundle`, JavaScript syntax checks, and the focused browser screen suite **16/16 passed**. At 360, 392 and 412 px widths, both controls stayed visible with no horizontal overflow. On synthetic entries, Recently Added First + Last 7 Days showed all three rows; clearing the filter restored the same rows and Rs 352,500 filtered ledger total. Browser plugin substitutes were used; native Android display and interactions remain unverified.

Synthetic before/after screen captures: [before](docs/ux-evidence/quiet-precision/android-register-before.png) Γö¼Γòû [after](docs/ux-evidence/quiet-precision/android-register-after.png). No accounting, database, sync, voucher, receipt, or update logic changed. Windows Gate C and actual Windows DPI remain deferred and unverified. PR #2 remains draft.

## Windows-origin expense editing ╬ô├ç├╢ Windows 2.6.7 / Android 1.0.8 (108)

Implemented and tested against disposable data. In Windows Settings ╬ô├Ñ├å Phone Access, choose **Allow register edits** for the specific paired phone and sync the phone once. Android can then queue edits for confirmed register entries offline. Windows still checks permissions, the backup epoch and the ledger revision before posting. The confirmed total stays in place while an edit is pending. Older servers leave the edit queued. Windows-origin edits use direct sync.

Focused checks cover permissions, old-server behavior, offline restart, Windows conflict, backup-epoch mismatch, retries, phone-origin edits, original vouchers and timestamps, receipt hashes and KB-22 amounts.



## Published baseline
Windows 2.6.6 sequence 17 stable and Android 1.0.7 sequence 8 testing prerelease are on the public binary release repository. Physical Android upgrade verification remains outstanding. See the previous KB22 development note for earlier test commands and the KB01╬ô├ç├┤KB21 audit for historical evidence.


## Released Windows 2.6.7 and Android 1.0.8
Windows stable sequence 18 and Android testing prerelease build 108 sequence 9 are published in KHARCHABOOK-LITE-UPDATES. The populated Windows 2.6.4 signed Settings upgrade passed. Packaged Windows single-device authorization and disposable Android client offline, conflict, and direct-sync tests passed. Android release certificate continuity and signed ZIP verification passed. No disposable Android device was attached, so signed APK in-place preservation and on-device Edit UI remain pending.
Anonymous Windows signed feed discovery and installer digest verified. Android APK and ZIP public downloads verified. Windows full offline ZIP remains local because its historical setup binaries contain private examples. No live installs.

Windows startup fix (development): Start with Windows now recognizes Setup-registered custom install paths. Four focused checks passed. Packaged upgrade and Windows sign-in verification pending.

Windows 2.6.8 (signed sequence 19): custom install startup verified in Windows Sandbox. Signed 2.6.7 upgrade preserved the disposable database and attachment hashes. Enabled Start with Windows from General and verified tray launch with --tray. Android remains 1.0.8.

Hosted Android checks: the existing Android 1.0.8 saved repository URL uses /releases/latest/download. Keep the exact Android signed manifest, signature and advertised APK on every new latest Windows release of the shared public updates repository. Verified the public downloads and Android trusted signature, code selection and APK SHA-256. Device install was not performed.

## Quiet Precision development acceptance
The UX branch includes current development history. The attached prototype and PR design specification guided platform CSS changes. Figma was rate-limited. The source inventory captured 1,208 template and handler references before changes. The count is not a functional pass count.
Unsigned packaged Windows Edge checks passed 18 targeted assertions at 1280Γö£├╣720, 1366Γö£├╣768 and 1440Γö£├╣900 across light and dark themes. Overview, exact amount search, register, entry preview, edit form, reachable Save, Cancel and General settings were exercised. Original ledger rows and totals matched. Packaged project suite passed supplier, filters, overall budget, contractor, receipt review, document list and milestone workflows.
Android shares the revised surfaces and Inter font, with source-level browser checks using simulated Android plugins. Full control-by-control acceptance, Windows scaling, native Android keyboard and device workflows remain open. Never ship this as fully verified. No production install or signing.
[Parity matrix](UI_FEATURE_PARITY_MATRIX.md) Γö¼Γòû [before and after evidence](windows/docs/quiet-precision-evidence)

Acceptance evidence: packaged Windows project and schedule suites both passed, including supplier, contractor advances, budget, receipt review, document listing, milestone, photo and correction history flows. The Android browser suite passed 15/15 at 360Γö£├╣760 with simulated native plugins. Stale status assertions were aligned with current text and the denied-edit case now targets a Windows-origin entry.

## Quiet Precision remaining parity acceptance
Baseline: Windows source 2.6.8 (issued stable sequence 19), Android 1.0.8. No application code changes in this acceptance checkpoint.
The static matrix consolidates repeated markup into template controls and retains the old source occurrences for traceability. Runtime-generated choices and all permission/validation branches are still incomplete. See the matrix for explicit evidence rather than inferring a pass from unchanged markup.
Packaged Windows: all eight Settings tabs navigated; Back Up Now and Verify passed; Merge and confirmation-gated Replace preserved disposable register/entry IDs, vouchers, timestamps, total and receipt/supporting-document SHA-256. The separate filtered export test exercised Excel and PDF save, then opened both files independently and verified the in-period Rs 144,900 entry and exclusion of out-of-period entries.
Packaged Windows Edge layout checks at 125% and 150% emulation passed on a 19-entry fixture with long text, large amounts, focus and reduced motion. The narrow register uses its existing compact entry action. Actual Windows display scaling remains unverified.
Source-backed Edge checks passed Bill Book PDF, Project File file upload/reuse/linking/removal and handover, authenticated LAN upload/view, import and bulk delete with History undo, and numeric validation. Prior packaged project and schedule passes reused. No application regression demonstrated. A zoom test locator initially targeted the hidden desktop table below the existing responsive breakpoint; corrected the check to target the visible entry action.
Android browser evidence remains 15/15 from prior acceptance. No disposable Android phone was available. Native keyboard, picker, camera, QR, installation, back navigation and on-device edit confirmation remain unverified. Advanced Settings actions, manual transfer UI, all export variants, shortcut coverage and all remaining matrix items are pending. PR stays draft.

- Quiet Precision draft: 14 additional risk-based workflows passed. [Evidence and remaining gates](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md).

## Release-critical follow-up
Five additional redesigned packaged Windows workflows passed: (1) manual encrypted transfer, password validation, cancelled unlock, correct unlock, Merge and Undo; (2) report logo upload, reload persistence and removal; (3) category rename cancellation/save and reorder; (4) receipt viewer invalid replacement rejection, successful replacement, cancelled removal and confirmed removal; (5) slash, Q, V, N and Escape with an unsaved draft restored on reopen and no posted transaction. Scripts: e2e_quiet_precision_critical.cjs and e2e_quiet_precision_critical_follow.cjs. IDs, vouchers, amounts, creation timestamps and totals were unchanged where checked. Prior attachment hash and API recovery results remain the evidence for byte integrity and recovery; viewer removal recovery was not exercised through the UI.
Windows NO-GO remains: redesigned device grant/revoke and denied UI after revocation, signed feed save/check/download/ready cancellation, backup destination and password settings, and receipt recovery through Recently Deleted still need direct UI evidence. Native Windows scaling and native Android checks remain separate unverified gates. No application code, live data or published releases changed.


## Quiet Precision final Windows gates ╬ô├ç├╢ 2026-11-15

Packaged PR #2 disposable acceptance: Phone Access grant/revoke and denied edit **PASS** using an encrypted simulated paired client; signed update feed save/check/download/ready/cancel, invalid feed, and current-version response **PASS**; receipt removal and Recently Deleted restoration with attachment SHA-256 and ledger identity checks **PASS**. Backup destination persistence/validation and encrypted backup/password/restore checks passed inside the app, but actual native Windows folder picker selection/cancel remains **UNVERIFIED**, so Gate C is not closed. Windows-only recommendation remains **NO-GO pending that native dialog check**.

Matrix updated: 609 unique static controls, 126 PASS, 2 covered by equivalent, 0 confirmed FAIL, 481 NOT TESTED. Do not interpret the 17 added control rows or these four workflow results as full parity. Android native/device checks and actual Windows DPI checks remain unverified. Evidence and limitations: [Quiet Precision risk acceptance](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md). No application behavior changed; PR remains draft.

## Native Windows acceptance follow-up ╬ô├ç├╢ 2026-11-15

Gate C remains UNVERIFIED. Desktop access failed at initialization with OS error 3 before the native folder dialog could be exercised. Actual 125% and 150% scaling were also unverified. Windows-only NO-GO remains pending the picker check. See [risk acceptance evidence](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md). Matrix counts are unchanged.

## Desktop access diagnosis ╬ô├ç├╢ 2026-11-15

Targeted recovery confirmed the desktop runtime still fails before plain JavaScript execution after a kernel reset. The exact missing internal path remains unknown. Active Windows console session and installed Node were verified. The packaged disposable Windows 2.6.8 app independently started and passed its health check, then its isolated process was closed. Native picker and actual 125%/150% DPI remain UNVERIFIED. No application defect was demonstrated. Windows-only NO-GO and all matrix counts remain unchanged. Detailed environment and package evidence is in windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md.

## Earlier checkpoint from main (2026-11-14)

Last reviewed from owner-shared reports: 2026-11-14. **This is an informational checkpoint, not independent certification of the installed software.**

## Installed versions (last documented)

- Windows: **2.6.4**, signed update sequence **15**.
- Android: **1.0.6**, versionCode **106**, signed update sequence **7**.
- Owner-confirmed working: Android QR pairing, Android expense editing, Windows exact amount search and ordinary direct Wi-Fi sync.

## Development/source evidence

- KB-01 through KB-21: **21/21 reported verified at development-source level**, with newer features not yet delivered in installed Windows 2.6.4.
- KB-22: quantity-based rate per 1, 10, 100, 1,000 or custom basis, reported implemented in Windows **2.6.6** and Android **1.0.7/code 107** development source.
- Latest owner-shared candidate report: **unsigned** Windows 2.6.6 and Android 1.0.7 candidates passed limited disposable checks. Signing and GitHub publishing were authorized for a subsequent Codex task, but no completion evidence for those steps has yet been shared here.
- Signed private Windows **2.6.5/sequence 16** was reported verified on a disposable Settings upgrade. Sequence 16 must not be reused.

## Outstanding verification and delivery

- Confirm latest exact Windows and Android local source trees are committed and pushed **after privacy/history review**. Do not infer completeness of this repo from this document.
- Verify selected release version, signing sequences, and exact signed Windows 2.6.6/Android 1.0.7 artifacts before release claims.
- Verify disposable in-place signed upgrades, KB-22 sync compatibility and file hashes for the exact candidates.
- **Public updates repo:** not yet created or verified. See [Release channels](docs/RELEASE_CHANNELS.md).
- GitHub-hosted update discovery and download: pending independent end-to-end verification.
- Real-device upgrades require separate owner authorization. Proxmox relay remains deferred.

## Definitions

- **Source verified** ╬ô├½├í packaged.
- **Packaged** ╬ô├½├í signed.
- **Signed** ╬ô├½├í published.
- **Published** ╬ô├½├í installed.
- **Installed** ╬ô├½├í owner-confirmed working.

Use exact GitHub commit/release links and signed manifests when updating this progress file. Never include private vouchers, financial data, receipts, signing keys or credentials.

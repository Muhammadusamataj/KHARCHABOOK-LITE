## 2.9.12 (sequence 88) - Fix Voucher Sequence refresh error & 1-click Cloud AI auto-connect

- **Fixed Voucher Sequence error after saving**: `refreshView` is now exported on `K` (`windows/static/app.js`) and awaited safely in `windows/static/missing_vouchers.js`, eliminating the `K.refreshView is not a function` error toast and refreshing the register immediately after applying voucher numbers.
- **Cloud AI 1-click auto-connect latest model**: saving an API key (or clicking **Auto-connect latest model**) now automatically ranks available models by latest stable version (preferring e.g. latest stable Gemini Flash/Pro over preview/embedding/TTS models), tests up to the top 3 candidates, and turns Cloud AI ON automatically. Manual model selection is now neatly tucked inside an optional collapsed **Choose model manually (optional)** section in both Settings → AI assistant and Books Assistant.
- Android stays 1.1.4 (carried byte-for-byte). No change to the data format (14).

## 2.9.11 (sequence 87) - Instant Show Amounts fix & customizable top floating Quick Pill

- **Instant `Show amounts` fix**: entering the right PIN now immediately disconnects the masking observer, removes `kb-hide-amounts`, closes the PIN modal, and redraws the screen in-place without relying on a full browser reload. Pressing `F5` / `Ctrl+R` or background status polling also syncs `privacy/status` so stale masking never stays stuck.
- **Customizable top floating "Liquid Glass" Quick Pill + collapsible sidebar (`Ctrl+\`)**: translucent frosted-glass command bar floating at the top center of desktop windows with quick access to sidebar toggle, plot/register switcher, Spotlight Search & Ask (`Ctrl+K`), `+ New` entry, Stock & Materials, Show/Hide amounts, and more.
- **Full customization in Settings → General** (or via the sliders icon on the pill): turn the floating bar on or off, add or remove any of the 11 buttons, reorder them with arrow buttons, or reset to default — changes apply instantly and are saved with your preferences (no data format change).
- **Cloud AI key save & auto-load available models**: saving a Gemini, Claude, ChatGPT, OpenRouter, or Groq key now strips accidental quotes, displays a persistent saved badge + inline error details, and automatically loads available models into the dropdown (with recommended chat models sorted first).
- Android stays 1.1.4 (carried byte-for-byte). No change to the data format (14).

## 2.9.10 (sequence 86) - Accurate material rates, Fix Voucher Sequence & multi-provider Cloud AI

- **Accurate average rates & units in Materials bought / Stock**: Bricks display per 1,000 (with per-brick rate underneath), Steel at 1 ton or more displays in tons and per ton (with kg total and per-kg rate underneath), and every material rate shows its exact unit without rounding fractional rates to integers. Existing `average_rate` API values stay unchanged.
- **One-click Fix Voucher Sequence tool** (Register Tools → Check & All Tools): preview and re-number entries chronologically (`by_date` or `each`), optionally protect older physical voucher files before a chosen date, edit any voucher inline before saving, and apply in one Change History batch (reserving paired phone voucher numbers).
- **Cloud AI API Keys in Settings → AI assistant**: added **ChatGPT (OpenAI)**, **OpenRouter**, and **Groq** alongside **Gemini (Google)** and **Claude (Anthropic)**, surfaced directly at the top of Settings → AI assistant (protected with Windows DPAPI). Added **My Rules (Mera Tareeqa)** personal instructions and **Cloud Vision bill/parchi photo reading** in Books Assistant (falls back gracefully to local Windows OCR when Cloud AI is off).
- Android stays 1.1.4 (carried byte-for-byte). No change to the data format (14).

## 2.9.9 (sequence 85) - One-page material totals, register search qty & Ask qty fixes

- **Right inside your Plot Register & Overview**: every Plot register now shows a compact **"Materials bought"** bar at the top (Bricks, Cement, Steel, Rait, Crush, Gera, Water Bowsers with exact total qty; click to expand the full table with entries, avg rate and total rupees, and click any row to filter entries right below). **Overview** also shows a **Total bought** row beside **Stock left on site** — no need to remember Stock, My Pages or Books Assistant.
- **One-page "Total bought (from your entries)" on Stock**: shows every material's total quantity, entry count, average rate and total rupees read directly from your register entries — regardless of what was used or left on site. Also includes **Water Bowsers** (`bouzer`/`bowser`/`bozer`/`tanker`). Click any row to open its entries in the register. Existing "left on site" cards also display **Total spent (Rs)**.
- **Register search bar shows Filtered Quantity**: when searching or filtering a Plot register, total quantity per unit now appears beside the filtered total and right underneath the **Qty** column (handles empty-unit entries like `BRICKS 9000`, `Cement 350 bags`, and `WATER BOUZER` without editing old entries).
- **Ask (`Ctrl+K`) empty-unit & Water Bowser fix**: `ask.quantity()` reads units from descriptions when `unit` is empty, infers the natural unit when `qty > 1`, normalizes `bouzer`/`bozer`/`bowser`/`tanker` → `bowser`, `bricks`/`eent` → `brick`, and `bori`/`boriyan` → `bag`, while leaving ambiguous `qty=1` entries uncounted.
- Android stays 1.1.4 (carried byte-for-byte). No change to the data format (14).

## 2.9.8 (sequence 84) - Faster updates, Ctrl+K Quick Jump & UI/UX polish

- **Settings → Software Updates never hangs on loading**: `checking` and `staging` both auto-poll cleanly on a single cleared timer (800 ms); clicking Check for Updates runs in the background (`?async=1`) with instant button feedback; Safety backup folder scans are cached for 30 seconds (mtime-keyed) so `/api/updates` polling does zero repeated disk scans.
- **Smart Quick Jump inside `Ctrl+K`**: typing a register, tool, or action name (*New Expense*, *Overview*, *Software Updates*, *Backup & Recovery*, *Toggle Table Density*, *Roman Urdu / English*) shows instant clickable Jump chips right above the answer.
- **UI/UX polish**: wider desktop workspace sheets (`.sheet.xwide` up to `1180px`) so Payables, Construction Stock and Accounting tables breathe without cramped scrolling; `K.toggleDensity()` instant Compact/Comfortable row toggle; clearer **Stock** vs **Construction stock** subtitles; subtle shimmer, busy-button and row-hover transitions.
- Android stays 1.1.4 (carried byte-for-byte). No change to the data format (14).

## 2.9.7 (sequence 83) - Full audit fixes and cross-module independence

- **Everything stays independent**: bulk delete in the register, editing entries linked to a completed stage or with freight/unit changes, converting a stock-linked entry to Unpaid/Part Paid, linking a stock-linked entry as a bill payment, editing/archiving a supplier bill linked to construction, editing/removing register-linked Payroll entries, and editing/archiving converted Estimates all work without cross-module locks. Modules keep their own history and let go of ownership links (`detach_entry` / `detach_bill`).
- **Accounting and data safety**: Backup Merge now remaps accounting `ledger_id`, `account_mappings.scope`, and `advances` links and never inserts lines into conflicted journals; `convert_paid` Undo cleanly unlinks/archives the supplier bill and restores receipts; `create_advance` validates payment account and reversal target; `receivables.settle` handles refunds on reversed invoices; `site_stock.merge` saves confirm-only merges; `attachments.maintenance` commits DB deletions before removing files; `attachments.thumbnail` uses unique temp files; root-level `vbaProject.bin` macros are blocked; `NaN`/`Infinity` input guards added.
- **Sync, relay and security**: multi-chunk receipt uploads clear staging on `hash_mismatch`; malformed sync integers return 400; `fails` resets on successful unlock; relay worker drops poison-pill malformed envelopes instead of stalling; Excel exports neutralize formula injection (`=`, `+`, `-`, `@`); `.xlsx` import handles missing `<dimension>` and enforces runtime size caps; filtered PDF statements drop spurious `"Rs "` prefixes and HTML entities in page 2+ headers; Hide-Amounts blocks desktop receipt/attachment exports and Demo mode blocks writing to `Downloads`; phone browser hides desktop-only Weekly Report / Missing Vouchers; global shortcuts stay off on the PIN lock screen.
- **Assistant & AI models**: Books Assistant supports `rate` corrections and classifies `"Steel Binding Wire"` as `"Binding Wire"`; AI model downloads resume cleanly when servers ignore `Range`, cap download size, clean up `.copy` on cancelled moves, and respect Cancel during speed tests; My Pages AI prompt documents `rate`.
- Android stays 1.1.3 (no Android release this time). No change to the data format (14).

## 2.9.6 (sequence 82) - Your entries stay yours

- **A linked entry is never locked**: if an entry is linked to construction stock, a stage, a supplier bill payment or a contractor advance, you can still change or delete it. The linked record follows when it can do so safely; otherwise it lets go: stock keeps its own history, a bill goes back to unpaid, an advance is cancelled with its posting. Nothing is silently counted twice.
- **Fixed**: after **Remove from stock**, deleting the entry still failed with a database foreign-key error.
- **Merge and backup**: a register name shared by two registers is no longer matched by name; a journal whose account cannot be merged is skipped whole, never half; a damaged password-protected backup gives a plain message; an **Unpaid** marker difference is shown as a conflict you can choose; unreadable money-received data is reported and never overwritten.
- **Phone sync**: a retried entry is compared on every field it sent; the 21st phone is refused with a clear message instead of silently removing the oldest pairing; a receipt over the per-entry limit is that file's conflict, not a failed sync.
- **Smaller fixes** from this audit in Ask, Books Assistant, My Pages, Excel import, receipt reading and the simple Stock page, each with a regression test.
- Android stays 1.1.3 (no Android release this time). No change to the data format (14).

## 2.9.5 (sequence 81) - Mark an entry Unpaid and keep it in the register

- **Paid/Unpaid marker**: open an entry and choose **Unpaid** under Payment status (or use the row menu: **Mark as Unpaid / Mark as Paid**). The entry, its amount and the register total stay exactly the same - only the marker changes. Unlike Unpaid (udhaar), which moves the amount to a supplier bill in Payables, this is a simple reminder that the supplier has not been paid yet.
- It works on entries linked to **Construction stock** too (those cannot be turned into a bill until the stock use is corrected), which is the case where the marker is the only option.
- The register shows an **Unpaid** pill on those entries and an **Unpaid** figure in the summary row. On the phone each such entry has an Unpaid chip and the ledger shows an unpaid total.
- **Fixed**: opening Payables, Receivables, Credit notes, Cash & bank or Bank reconciliation from **All Tools** did nothing when that register was already the open one.
- **Fixed**: on Sundays the weekly card showed "This week's report is ready" in English even in Roman Urdu.
- Undo works from Change history; backups, merge and restore keep the marker. Android stays 1.1.3. No change to entries, accounts or the data format (14).

## 2.9.4 (sequence 80) - Stock counts each delivery once

- **Stock**: what came is read from your entries only. Deliveries saved earlier in Construction Stock are listed under "Earlier stock records, not counted", so nothing counts twice; press **Count it too** only for one that has no entry.
- Every line of "Came, from your entries" has **Change** (or **Don't count** for an earlier record you counted).
- Earlier stage uses from Construction Stock now have **Edit** and **Remove** on the Stock page (the edited one counts instead; a removed one can be counted again). The earlier records themselves are never changed.
- A **site count of 0** (nothing left) is saved.
- Android stays 1.1.3. No change to entries, accounts or the data format (14).

## 2.9.3 (sequence 79) - Updates arrive by themselves

- **Checked as soon as the app starts, then every minute**: 15 seconds after Diwan-e-Hisaab starts, and every minute while it runs, also when it lives in the tray. Each minute reads only the small signature file (under 100 bytes); the update list is read again only when it changed, and at least every 6 hours.
- **Installed by itself**: a found update is downloaded and verified, your data is backed up and checked, and the update is installed. With the window closed it installs in the tray and comes back in the tray; with the window open it waits until no entry form is open, then the app opens again by itself. Software Updates keeps the choices: Every minute (recommended), Every hour or Every day, and Auto install, Ask me or Off. Copies that were set to ask once a day move to the new choices once; Off stays off.
- Fixed: the old "Every 30 minutes" choice only ever checked hourly.
- Fixed: an update no longer stops when a receipt file is already missing from the books (the update never touches receipts; the backup before it keeps everything that exists). Anything that stops an update is now written to the log.
- Fixed: **Weekly report** and **Entries without a voucher number** opened with "Not found".
- Fixed: right after **Save to My Pages**, changing the period or grouping could show "Cannot read properties of null".
- **Sidebar**: Overview, Registers, All Tools and Reports at the top; the buttons at the foot always stay in view; My Pages and Registers scroll together in one place. Accounts and Needs Attention moved to All Tools (Accounts overview, Needs attention), as asked.
- **Android 1.1.3** in the same release: checks 15 seconds after the app opens and every minute while it is on screen (only the tiny signature file each minute). Android itself still asks you to tap Install.
- No change to entries, accounts or the data format (14).

## 2.9.2 (sequence 78) - Stock the simple way, All Tools, Roman Urdu, payment status

- **Stock** (plot register top bar › Stock, or All Tools): what came is read straight from your entries ("Cement 150 bags", "Crush 02 Dumper"); press **Used on work** to say what a piece of work took (several materials at once, and its labour); **Site count** corrects what is left. Each material shows what is left on site, came, used and its average rate; each work shows its materials at your purchase rate, labour and total. Entries the app cannot read for sure ("GERA 06 DUMPER" with quantity 1, "delivery pending") are listed to confirm once. Older Construction Stock records count once, never twice. The Overview shows what is left on site.
- **Construction Stock and the Books Assistant open again** when an older stage use is larger than its delivery (for example "Raft on 2026-12-08: 0.5 kg short in the recorded batch"): the page lists it with **Correct the used quantity**, and new stock can be recorded as usual. A new shortfall is still refused.
- **Payment status after saving**: open a saved Paid entry and make it **Unpaid (udhaar)** (the amount moves to a supplier bill, with its receipt) or **Part payment** (what was paid stays, the rest is owed). A part payment has **Pay the rest now**. Nothing is counted twice and every step can be undone from Change history.
- **All Tools** (sidebar, key 4): everything the app can do in one searchable page, grouped by the job; opening a register tool first opens that register. **Reports** has a library of every report at the top. **Rate summary** has its own item in the plot's Construction menu. The Overview shows **New in this update** (close it once) and keeps a short line for budget alerts and the phone when nothing is wrong.
- **Roman Urdu** (Settings › General › Language, or the button at the foot of the sidebar): every screen, message and the PDF statements in Roman Urdu. Your own entries, names and categories are never changed. English stays as it was.
- **Receipt photos**: bank transfer screenshots now give their amount ("PKR 483,000"); a photo that failed with an error opens.
- **Android 1.1.2** in the same release: Roman Urdu (Settings › Appearance › Language) for every screen and the PDFs you send; the PDFs sent to WhatsApp are clean tables (title, summary boxes, columns, page numbers).
- No change to entries, accounts or the data format (14). Stock records are kept with your data and in every backup.

## 2.9.1 (sequence 77) - Site tools: Stage Hisaab on the phone, rates, budget alerts, weekly report

- **Rate summary** (Construction Stock): for each material the latest rate and how it changed, the average rate (weighted by quantity), month by month, and each supplier's average, cheapest first. My Pages understands rate pages too, for example "cement ka rate mahine-wise".
- **Budget alerts** on the Overview: any Plot budget, phase budget or head budget at 80% or more, with what is left or how much it is over. Only reads the budgets you set.
- **Weekly report** (Overview > Weekly report): Monday to Sunday, the spend of each register against the week before, the biggest heads, stock used on each stage, stages with no labour, and entries still missing a voucher number or category. Go back week by week.
- **Entries without a voucher number** (register Project Tools > Check): see them with the numbers they would get, one number for each date or one for each entry, then give them all at once. The next free numbers are used, never one already taken or kept for a phone.
- **Stuck on a phone**: the Overview lists what a paired phone could not send at its last sync (receipts, entries, proposed edits, entries with no voucher number). It is a list only; the books are not changed.
- **Android 1.1.1** in the same release: **Stage Hisaab** for each Plot (each stage's cost, material and labour, finished stages, material on site, budget meter, head budgets and rates), budget alerts on Home, the weekly report, **Send** a register, a supplier's hisaab or a My Page as a PDF through WhatsApp or any app, and voucher numbers for phone entries from the numbers the computer keeps for the phone.
- No change to entries, accounts or the data format (14).

## 2.9.0 (sequence 76) - KharchaBook is now Diwan-e-Hisaab

- **New name**: the app is now called **Diwan-e-Hisaab** (دیوانِ حساب). The window, the sidebar, the sign-in page, the tray menu, messages, PDF reports, the installer and the Start menu and desktop shortcuts use the new name. Excel, PDF and receipt files you export now start with Diwan_.
- **New logo**: the Mohr seal (a gold and white ring around the letter د on green) is the icon of the program, the installer, the tray, the browser tab, the sidebar and the About card.
- On update the old KharchaBook Lite shortcuts are replaced with Diwan-e-Hisaab ones. Your data stays where it was (the same data folder and file); the program folder, the backups folder and older backup files keep their names, and older backups still restore.
- The phone app gets the same name and logo in Android 1.1.0. Phones and computers pair and sync exactly as before.
- **Register page**: the actions sit in one row beside the name: Books Assistant, **Construction** (Construction Stock, Construction Schedule, Project picture, Supporting Documents), **Export** (Excel, PDF), Project Tools and Add Expense. Shortcuts E and P still export.
- **Overview**: one **To do** card (Tidy up, Needs Attention with how many items wait, Accounts checks), a slim Ask line, four cards (Total spent, This month compared with last month, **Owed to suppliers** from open Payables bills, Today), each register with this month and its three biggest heads beside Quick Add, and the suppliers still to be paid beside the monthly chart. Duplicate cards (Project spending, General spending, Spending by Register) are gone.
- **Phone receipts on any entry**: a phone paired with this computer can now add a receipt to any entry, including entries made on the computer. Only the receipt is added; the entry is not changed, and the receipt shows which phone sent it. Receipts an older version refused for that reason are sent again by themselves once the phone syncs.
- **Android 1.1.0** in the same release: the new name and logo; when something did not reach the computer the sync bar shows **Review**, which opens Needs attention with every receipt, entry or proposed edit the computer did not take and the reason in plain words, with Send again, Remove from phone, Open or Discard proposed edit.
- No change to entries, accounts or the data format (14).

## 2.8.15 (sequence 75) - My Pages: write what you want to see, get a page from your books

- **My Pages** (**+ New** › Page; saved pages are listed in the sidebar): write what you want to see in Roman Urdu or English, for example "cement ka stage-wise hisaab", "is mahine ka kharcha category wise", "Baber ko kitne diye har mahine" or "bijli bill har mahine". The app makes a page with the total, a bar chart, a table and the entries behind it.
- Change a page without typing again: period, group by (category, item, stage, month, week, day, person, register), amount / quantity / number of entries, registers, chart and entries.
- **Save** a page and it stays under My Pages in the sidebar. It is worked out again from the books every time it opens, so it is always up to date. Rename, reorder or remove it at any time.
- Stage pages come from Construction Stock: what was used and spent on each stage, with labour, stock and transport columns, and the quantity of a material on each stage.
- With the Books Assistant's AI turned on (Claude, Gemini or your own AI server), harder requests are understood better. Only your request and the names of categories and stages are sent; never entries, amounts, registers or names of people. Without the AI the app's own rules make the page.
- Read only: making, saving or removing a page never changes an entry. Saved pages also appear on the phone (Android 1.0.24).
- No change to entries, accounts or the data format (14).

## 2.8.14 (sequence 74) - A new look: dark sidebar, + New, summary cards, status pills and a full-page entry form

- **Sidebar**: dark green, with a big **+ New** button at the top. It opens one menu to start an Expense, a Multi-line Voucher (inside a register), a Register or an Excel import.
- **Overview**: the totals are now a row of cards (Total spent, Today, This month, Project, General). Tidy up and Needs Attention stay above them; Recent Transactions now comes before Spending by Register.
- **Register table**: a new **Status** column with coloured pills: Paid, Part paid (part of an unpaid supplier bill), Adjustment, and Check bill (the supplier bill needs a look in Payables).
- **New / Edit Expense** opens as a full page beside the sidebar on a PC window, with Save always visible at the bottom. On a narrow window it stays as before.
- Every feature, button and keyboard shortcut is unchanged. No change to entries, accounts or the data format (14).

## 2.8.13 (sequence 73) - Books Assistant answers, remembers, checks the week, reads bills and undoes

- **Ask from your books**: "raft pe kitna kharcha hua?", "cement kitna bacha?", "Baber ko kitne diye?", "how much steel was used?". The answer comes from Construction Stock and the register (the same figures as the stage card), says what is not recorded yet (no labour, unpriced lines, purchases not in stock), and drafts nothing.
- **Remembers**: a purchase written without a price shows the last rate of that item (this Plot first) with a "Same rate" button; a price far from the last one is flagged. A name spelt a little differently ("babar") is matched to the one in your books ("Baber") and the line says so.
- **Weekly check**: "is hafte ka hisaab" or "weekly check" lists this week's entries, stock used per stage, stages where work happened but no labour was recorded, contractor amounts still to pay, and the "What is missing" count.
- **Bill photo**: "Bill ki photo" reads a printed bill on this PC (Windows text reading, no internet) into draft purchase lines with the shop, bill number and date. Quantity, rate and amount are used only when they agree. After saving, the photo is attached to the entry. Handwritten bills often cannot be read; the Assistant says so.
- **Undo the last save**: "abhi wala save wapas karo" (or "Ye save wapas karo" under the saved message) shows what will go back and asks to confirm. It works only while nothing else has changed since; new entries go to Recently Deleted, stock and contracts go back exactly.
- Better understanding of Roman Urdu: "raft ke liye" means "for raft", and a rate written after the verb ("cement 500 bori liye 1450 rate") is kept.
- No data-format change (data format 14).

## 2.8.12 (sequence 72) - Software Updates in plain words

- Settings > Software Updates now says **Updates from: KharchaBook official updates (signed)** instead of showing a web address.
- The folder and web-address choices moved into a closed **Advanced** section (for updating a PC without internet, for example from a USB drive). **Use Official** there switches back to the official updates.
- A new installation is set to the official updates from the start, so **Check for Updates** works without setting anything. Your current setting is kept.
- Every update must still carry the KharchaBook publisher signature. No data-format change (data format 14).

## 2.8.11 (sequence 71) - Books Assistant answers in your language

- The Plot button **Hisaab Saathi** is now called **Books Assistant**, like the rest of the app.
- Write in Roman Urdu and it answers in Roman Urdu, as before. Write in English ("376 bags of cement used on raft", "gera was on compaction, not lean", "check my entries") and the replies, questions, draft lines, the "What is missing" list and its buttons come in English. Write Roman Urdu again and it switches back.
- English sentences are understood without the cloud AI too: "bought 500 bags cement at 1450", "paid the mason 25,000 for raft", "steel on raft was 8372 kg, not 8382", "contract with Baber for excavation, total 500000".
- Your saved entries are never translated. A draft is saved exactly as you last saw it. No data-format change (data format 14).

## 2.8.10 (sequence 70) - Hide amounts, and the demo opens in the same window

- **Hide amounts** in the sidebar: every amount shows as dots while the app keeps working, so names, dates and descriptions can still be read and entries added. **Show amounts** asks for your PIN (the same wait after wrong tries as unlocking).
- Settings > Privacy & Demo > **Hide amounts when KharchaBook opens**: the amounts are hidden every time the app starts. This can only be switched off after the amounts are shown with the PIN.
- While the amounts are hidden, PDF/Excel exports, printing, statements and the backup download are refused, so amounts cannot leave the app in a file. Receipt photos are shown as they are.
- **Show demo** now opens the demo in the same window. In 2.8.8 the demo window could open behind the locked window, so only the PIN screen was seen. **End demo** comes back to your PIN screen.
- **Lock** (Ctrl+L) still hides the whole app. The PIN does not encrypt the data file. No data-format change (data format 14).

## 2.8.9 (sequence 69) - Hisaab Saathi fixes what is already saved

- Tell **Hisaab Saathi** what is wrong in plain words and it fixes the saved stock and stage lines:
  - wrong item: "10 kg steel asal mein binding wire thi";
  - wrong stage, or no stage yet: "gera lean ki bajaye compaction pe thi", "2 nov wala water bowser compaction ka tha";
  - wrong quantity on a stage: "raft pe steel 8372 kg laga tha, 8382 nahi";
  - a wrong purchase out of stock, and deleted too: "2 nov wali bricks entry stock se nikalo aur delete karo" (only while none of it is used);
  - a contractor's total: "Baber ka theka excavation aur backfilling 5 lakh". His payments already in the register are added and what is left to pay is shown.
- When more than one saved line fits, Saathi lists them and you choose. Nothing is saved until you press "Theek hai, save karo"; History keeps every old line with your words as the reason, and register amounts do not change.
- Write **"meri entries check karo"** to see "Kya missing hai". It now also finds a stage line saved under the wrong item, an entry whose name says its stage ("Compaction Test"), labour on no stage, and payments that look like contract instalments without an agreement. Most have a ready **Theek karo**.
- No data-format change (data format 14).

## 2.8.8 (sequence 68) - PIN lock and Demo mode

- New in Settings > **Privacy & Demo**: set a PIN (4 to 12 digits) and the app can be locked. A locked app shows only the PIN screen: no amounts, registers or reports until the PIN is entered. **Lock** in the sidebar (or Ctrl+L) locks it at once; after 5 wrong tries it waits a little longer each time.
- **Show demo**: opens a separate demo book with made-up plots and entries in its own window, so you can show someone how the app works. Your real books are locked while the demo runs, and the demo cannot open, back up, restore or change your real files. **End demo** closes the demo window; your books open again with your PIN.
- Forgot the PIN: unlock with **Windows Hello** (fingerprint, face or Windows PIN) where the PC has it, or with the **recovery code** shown once when you set the PIN (write it down or print it). Then set a new PIN.
- The PIN hides your books inside the app; it does not encrypt the data file on disk.
- Phone: Android 1.0.21 stays current (no change). No data-format change (data format 14).

## 2.8.7 (sequence 67) - Stage search: what each stage used and cost

- Plot registers: type a stage or sub-stage name in the search box (for example **raft**, **lean** or **foundation**) and a card shows what that stage used and what it cost: each material with its quantity (steel also in tons), the total, and the split into stock issued, direct material, labour, transport and services. Typing the main stage (foundation) adds up all its sub-stages and lists each one with its cost; press a sub-stage to open just that one. The figures come from Construction Stock; nothing is saved by searching. The entries list below works as before.
- A wrong Plot purchase that is in Construction Stock can now be removed: when Delete (or an amount, date or quantity edit) is refused, the message offers **Remove from stock**. It shows what leaves stock and the stock after, needs a reason (kept in History), and is refused if any of that purchase was already used in a stage. Then the entry can be deleted or edited as usual.
- Plot vouchers fill themselves: the same date as your last entry keeps its voucher, so a week's entries entered together share one; a new date gets the next number (V12 then V13), counted over every voucher in the register. You can always change it.
- A cleaner look: green accent, white cards on a light grey page and stronger headings (colours and weights only; layout, compact mode and the phone layout are unchanged; light and dark themes).
- No data-format change (data format 14).

## 2.8.6 (sequence 66) - Hisaab Saathi, cleaner screens, faster saves (with Android 1.0.21)

- New on Plot registers: **Hisaab Saathi**. Tell it in plain Roman Urdu or English what came to site, what was used on which stage and whom you paid. It shows a draft line by line, asks when something is unclear (for example 8.5 kg or 8.5 ton, which purchase a delivery belongs to), and saves only when you press "Theek hai, save karo". If the books changed after the preview, it asks you to look again before saving.
- It brings register purchases into Construction Stock (including a delivery made of several purchases, such as a 7 ton balance plus a 5 ton new order), records stock used per stage, and adds labour entries linked to their stage. Figures are never guessed: every number in the draft is one you typed or one the books already hold.
- "Kya missing hai" lists purchases not in stock, deliveries still due, stages without labour, and entries whose note names a stage but which are not in its costs, with one-press fixes.
- Optional cloud AI (Claude or Gemini with your own API key, saved protected on this PC). For Claude, Anthropic's server-side fallback is on: if the chosen model is busy, Anthropic may answer with another Claude model. Sent: your message, stage and item names, today's date and the draft lines. Never sent: register entries, amounts from your books, receipts or the database (answers you pick from a list stay on this PC). Whatever you type yourself, names included, is sent. Without a key it uses your own AI server, then built-in rules.
- Overview adds a mobile-only spending-at-a-glance summary. Construction Stock adds a shortcut to its existing action form and groups the existing actions without changing their behavior.
- Desktop Overview reduces redundant vertical spacing so the full spending summary fits within a standard 1280×800 viewport.
- Desktop Register trims toolbar and section spacing while preserving input sizes; the existing Compact row-density choice now applies to its entries table.
- Desktop Reports keeps the primary PDF export available while scrolling; narrow layouts retain the original export action at the end of the form.
- Accounts keeps Daily tabs visible and places Reports and accountant tools in accessible, collapsible groups; the active group opens automatically, and setup actions appear only on relevant setup sections.
- On the Accounts Summary, reconciled desktop books show key money totals before routine checks; phones keep attention checks first, and a totals mismatch stays prominent on every size.
- Needs Attention review: each entry's checkbox, details and its own Add receipt / Mark receipt not required buttons now form one group; the checkbox no longer wraps onto the previous entry's line (desktop and phone).
- Payables and Receivables lists read left-aligned; long bill and invoice names no longer wrap centred.
- Settings: status-card text (Software Updates, Backup) no longer splits ordinary words mid-word, while long folder paths still wrap; Reports & Branding's "Statement header" label no longer touches its card.
- Payroll: an employee can now be edited (name, role, monthly salary), marked inactive or active again, and removed when they have no entries; a payroll entry that is not in a register can be removed (two clicks, no pop-up). An entry that is in a register still says to change it in the register. Inactive employees are not offered for new entries.
- Payroll looks like the other Accounts screens: aligned amounts, readable types ("Advance/Loan", not "advance"), dates such as "10 Nov 2026" and months such as "Nov 2026", the help text once, full-width fields on a phone and each row as a card there (no sideways scrolling). The month now defaults to this computer's month, not the UTC month.
- Construction Schedule: a long list of milestones now scrolls inside the dialog, so every milestone can be reached (later milestones were cut off).
- Saving an entry is about twice as fast (measured 168-184 ms -> 89-106 ms per save on a copy of real data). One idle database connection stays open while the app runs, so SQLite no longer checkpoints and deletes its journal after every save. Data safety settings are unchanged.
- Phone (Android 1.0.21): the Offline notice stays after Refresh; dates read like Windows ("10 Nov 2026"); quick-entry card padding and register buttons match; Settings "Scan pairing code" and "Use PIN" fill the card width; the register search hint fits on small phones.
- No data-format change (data format 14).

## 2.8.5 (sequence 65) - Your AI server answers everyday questions and learns from you

These features work only when Settings > AI assistant > "Your own AI server" is in use.
- Everyday questions: the Ask box now sends any question to your AI server when you press Enter. That includes building tips, general advice and a "why" about your spending. Answers are short, in simple English, and add a reminder to confirm rates and site decisions locally and to ask an engineer about the structure.
- "Why is spending so high this month?": Ask works out the exact figures first: total, heads, rates and last month. The AI then explains only those figures. Any amount the AI writes that is not in those figures is shown as "[amount not checked]". Only those figures and your question are sent, never names, receipts or other entries.
- The AI reads the KharchaBook guide: a built-in guide to every screen. It picks the parts that match the question, so answers use the real menu names.
- Teach your AI: Settings > AI assistant > "Teach your AI server". "Open notes" opens your own AI notes.txt (rates, site rules, words you use), which the AI follows. Every AI answer has Right / Wrong buttons and a box for the right answer. Ratings are saved on this PC (ai-feedback.jsonl), and your corrections are used as examples for similar questions.
- Phone (Android 1.0.20): Ask the guide gets the same answers and Right / Wrong.
- No data-format change (data format 14).

## 2.8.4 (sequence 64) - Away-from-home phone sync and your own AI server

- Sync away from home (Tailscale): Settings > Phone Access has a new switch, off by default. While it is on and this PC is connected to Tailscale, a paired phone with Tailscale on can sync from anywhere. The extra listener serves only the encrypted sync (no phone-browser pages, no PIN pairing) and only on this PC's Tailscale address. Phones need one new QR scan after the switch is turned on. Android 1.0.18 already supports it.
- Your own AI server: Settings > AI assistant > "Your own AI server (optional)". Type the address of Ollama on another computer in your Tailscale network (or on this PC), Find models, Test and use. While it is in use, the Ask box's AI guide answers from it instead of a model on this PC. Only addresses on this PC, your own network or Tailscale are accepted, and only your question and the built-in help note are sent, never your entries, amounts or names. A server that is off gives one plain message and the built-in guide.
- Ask the guide from the phone (Android 1.0.19): the phone sends how-to questions over the encrypted sync channel, and this PC answers with the same guide and AI. Nothing is written on either side.
- No data-format change (data format 14).

## 2.8.3 (sequence 63) - Shorter phone browser sign-in

- Phone browser access now signs a phone out after 7 days without use (was 30) and at least every 30 days after sign-in (was 90), because browser access is not encrypted on the Wi-Fi. Sign in again with the passcode. The Android app is not affected.
- No data-format change (data format 14). Android 1.0.18 is unchanged.

## 2.8.2 (sequence 62) - Deep audit fixes, safer updates and editable stage costs

- Version consistency is now tested: app.py, the installer metadata (version_info.txt, NSIS default) and the top CHANGELOG entry must agree. A mismatched build is refused before packaging and by `python tools/checks/check_all.py`.
- The signed-update browser gate is version-aware: it accepts the published feed and refuses any release older than the running build (the old fixture waited for 2.6.8, which 2.8.1 correctly ignored); whenever a newer release exists it still verifies download size/SHA-256 and the Not Now cancel path.
- The daily-expense browser gate runs in the shared disposable harness (free port, today's date) instead of needing a hand-started server on port 19053, so no browser test stays permanently skipped.
- A dashboard payload that cannot read preferences or counts now writes the reason to kharchabook.log instead of failing silently.
- windows/migrations/README.md states plainly that the .sql files there are historical notes; migrations live in store.py.
- Accounts: after a journal is reversed from the Journals screen, the bill, invoice, payment, receipt, credit note, transfer, advance or opening balance it belongs to is never reversed a second time by its own screen. Such a bill or invoice shows "Needs review", is no longer counted as owed, and can still be edited (posted again) or archived; a reversed payment or receipt is cleared with "Correct link"; a reversed transfer or credit note can be marked reversed; a reversed opening balance can be entered again.
- Bills whose payment entry was deleted: Payables aging and the accounting summary now show exactly what the supplier still owes in the books (the bill less the payments that still exist), and "Correct link" on the deleted payment works instead of being refused.
- Contractor advances: an advance that was already returned on the advance screen can no longer be reversed again from the Journals screen, and the same advance cannot be returned twice, so the money is never counted back two times. The books self-check also reports an advance cancelled twice.
- Party ledger: a bill, invoice, payment, receipt, credit note or advance reversed from the Journals screen now shows a "Reviewed journal reversal" line that cancels it, and a bill payment whose entry was deleted is no longer counted, so each party's balance matches the books, Payables/Receivables aging and the summary.
- Changing the date of a bill or invoice moves its cost or income to the new month; the old month no longer keeps it.
- Correcting a bill payment or customer receipt link takes the money out on the date of that payment or receipt, not on the day the link was made or corrected, so month-end cash is right. (A receipt correction had started using the wrong date in the unreleased fix; that is corrected too.)
- A credit note can only be applied to invoices of the same customer.
- Amounts with half a rupee round up (2.5 becomes 3) everywhere: typed entries, Excel/CSV imports and a register's opening amount, the same rule as discounts.
- Bringing back a deleted register from Deleted items keeps every entry's note, supplier, discount, quoted-rate basis and plot-cost mark. A register deleted with an older version also keeps the notes and suppliers that were still saved.
- Undoing a category rename that also renamed the entries now works (it used to stop with an error) and keeps the entries' notes.
- Restore or Merge from a good backup now repairs a receipt photo on this computer that was damaged but kept its size. Before, the safety copy refused the damaged photo and blocked the restore. The damaged copy is kept in the Safety backups folder.
- After a Merge, the result and the History line show the number of entries added, not a list of budget numbers.
- A filtered Excel export keeps its "Filtered: ..." note when some entries have a quoted-rate basis.
- Replacing the data from the "data can't be opened" screen now tells paired phones that the computer's data was replaced, the same as a normal Replace.
- A phone receipt sent to a computer whose data was never synced (or was just restored) gets a clear "not allowed" answer instead of an error.
- Merge keeps each copied entry's "last changed" time.
- Ask: "cement mai kitna laga" now means "cement, all dates". "mai" is read as "in", not as the month May (typing "may" still means May).
- Ask: a date such as "steel 1 nov se 12 nov" no longer picks the register "Plot 12" because of the 12; every register is counted. "plot 12 november" still means the register Plot 12.
- Ask: words are matched whole, so "sand" no longer counts "Bricks two thousand", and "ali" no longer finds Bilal or Khalid, in totals, paid-to names and udhaar.
- Smart entry: a size in the description ("Marble 2x2 100 sft", "Tiles 12x24 10 boxes", "20 ft x 4 inch") is no longer offered as quantity x rate, and "Bricks 5000 nos @ 18000 per 1000" now works out to Rs 90,000 (it offered Rs 90,000,000). On a plot register "Fill" also fills the rate basis. The phone does the same.
- Ask understands months written in Roman Urdu: nawambar, aktubar, disambar, agast, sitambar, julai and similar spellings.
- Entry Preview: the "All ... entries" line under "Same item in your book" now shows exactly the entries and total that "See all" opens in Ask (a word like "May" in the description is no longer read as a month).
- Unusual-amount note: a quantity written in the description ("Cement 100 bags") is now taken into account, and prices bought per ton are no longer compared with prices per kilogram, so these no longer show a false "extra zero?" or "missing zero?" warning. The phone does the same.
- Reading a receipt photo: a picture larger than 60 megapixels is now refused with a clear message instead of being processed.
- Reading a receipt photo: a tax number (NTN / STRN) or a landline number such as "042 35761234" no longer hides the total, "Total Bill 12500" is no longer offered as a bill number, and a quantity printed next to the total ("Total 3 750") is no longer joined to it; such a total is marked "check". The phone reads receipts the same way.
- Ask: "steel 12th nov", "steel 1st se 12th nov", "cement 12 bags nov" and a single date such as "steel 12/11", "12-11-2026" or "2026-11-12" no longer pick the register "Plot 12"; a single date now means that one day, not the whole year.
- Smart entry: "Bricks 5000 nos x 18000/1000" now also works out to Rs 90,000; "@ 250000 per 1000 kg" and "@ 15000/2 trolley" are no longer divided by 1000 or 2; and a size with a unit before the real quantity ("Marble 2x2 ft 100 sft @ 250") is no longer taken as the quantity.
- Entry Preview: the unusual-amount note for a saved entry compares a kilogram entry only with kilogram entries, as the entry form does, so it no longer says "much lower" next to ton entries.
- Ask AI (offline model): any amount the model writes in rupees that the app did not supply is now hidden, including small amounts and an amount at the end of a sentence ("Rs 999.").
- Going back to the previous version is safer: the helper waits until KharchaBook itself has really closed (up to a minute; if it does not close, nothing changes), then swaps the program files one checked step at a time. If a file is still in use, every step already done is put back and the current version opens again, so the program folder is never left with the old program and the new program files mixed, and the previous version is kept for another try. A safety copy of the data is made first.
- Installing an update or going back to the previous version now also works when the Windows user name or the program folder has letters such as ü or Urdu letters in it.
- Automatic updates: after a download fails, the daily check for updates keeps running, so a corrected update from the publisher is found the next day. The same failed download is tried at most 3 times (once an hour) until that next check, instead of every hour forever.
- Updates: a release candidate (rc) is now newer than a beta of the same version, so a beta tester moves from beta to rc and is never offered an older beta again.
- AI models: the folder's model list can no longer point at a file outside the AI folder. Such an entry is ignored, so moving or deleting models never touches a file outside the folder.
- AI models: "Use existing folder" checks every model file again and no longer shows a damaged copy as Ready because the copied list said so. Choosing another AI folder while a download, check or move is running is refused until it ends.
- Phone sync: a receipt sent from the phone is attached only to an entry that phone recorded itself (or one it was allowed to edit and did edit). A computer entry, another phone's entry, or an entry the phone only sent a refused copy of gets a clear "can only be attached to an entry recorded on this phone" answer.
- An entry linked to a stage cost can have its amount, date and quantity edited; the stage cost follows (also on undo). Stock bookings, completed stages and moving to another register still refuse with a clear reason. Data format 14.
- Backup Merge after such an edit works both ways: keeping this computer's version keeps its stage line too, and taking the backup's version brings the backup's stage line with it. Other entries in the backup still come in; a real difference in the stage history is still refused with its plain reason.
- Direct material saved in another unit than the entry (steel bought in tons, counted in kg) now follows a quantity edit in kg; a unit the material cannot be counted in is refused instead of leaving a mismatch.
- Changing only the unit of a labour, transport or service entry now changes the unit on its stage line too.
- Go Back refuses a previous version that cannot open data format 14 (2.8.1 and older) and says why; the check comes from the data format, not a fixed version. A backup or database from a newer KharchaBook now names its data format in the message.
- Phone sign-in: wrong passcodes sent all at once are now counted before the passcode is checked, so the lockout after 5 wrong tries also works against fast parallel guessing. Lockout times are unchanged.
- Phones now see a plain "Something went wrong" message on an unexpected error. The full detail stays in the computer's log and on the computer's screen.
- The phone sign-in cookie lifetime now follows the server session limit (still 90 days after sign-in, 30 days without use).
- Phone Access and the phone sign-in page now say to use phone browser access only on a Wi-Fi you trust, because browser access is not encrypted on the network. Turn Off or changing the passcode signs out every phone. Android app sync is encrypted separately.

### Android phone app 1.0.18 and phone pairing on Windows
- H1: Pairing with a PIN is now safe from a fake computer on the same Wi-Fi. Windows must first prove it shows the same PIN before the phone sends its secret key. Phones that are not updated still pair as before; an updated phone asks you to update Windows (or use the QR code) if Windows is too old.
- H9: Editing an entry at the very moment the phone is syncing no longer loses the edit: either your change reaches the computer, or the phone tells you the entry is already with the computer.
- H10: Deleting an entry at the very moment the phone is syncing no longer sends it anyway: either it is deleted and not sent, or the phone tells you it is already with the computer.
- H11: After the computer is restored from a backup, an entry that was sent but never confirmed is listed for review (Send again / Remove) instead of being sent again on its own.
- H12: Pairing the phone again with the same computer no longer leaves an entry stuck as "failed". The phone sees the computer already has it, and Home and the register show the same totals.
- M2: Receipts that can never be sent (their entry was removed from the phone, deleted on the computer, or needs review) no longer show as "waiting" forever, and a refused receipt no longer stops the whole sync. Removing such an entry, and the 90-day clean-up, also delete its photo files from the phone.
- M2 (follow-up): When Windows briefly cannot take a receipt (for example its disk is full), the phone no longer marks the receipt as "not sent" for good. It keeps it waiting, shows the reason after sync, and sends it on a later sync once Windows has space.
- M3: "Paid to" names typed on Windows now appear on phones that already had registers from before version 1.0.16 (the phone downloads every register again once).
- L8: A voucher number typed on Windows for a phone entry is now recognised on the phone: it no longer counts as "without a voucher number" or offers "Give voucher number".
- L9: Several phone requests at the same time (for example sync while a summary refreshes) no longer fail with a "replay" error; the phone sends them one after another.
- New on the phone: quick entry from Home, offline Excel/PDF export of a register from the phone's last-synced copy, a ZIP of an entry's receipts, and an Appearance setting. None of these change computer records.
- The phone finds its computer again after the Wi-Fi changes (asks Android for KharchaBook computers nearby before the older address scan). When another KharchaBook computer answers on the same Wi-Fi, the phone skips it and keeps looking for its own.
- Offline PDF export covers every row across several pages, with the Entries/Net footer on the last page. Excel/PDF exports show the active search or filter, have a Status column (confirmed / phone only / conflict / not on computer), keep voucher numbers like 0012 as text, and leave conflict / not-on-computer entries out of Net (shown on their own line); the register's filtered net line does the same. The PDF notes that Urdu text needs the Excel file.
- Saving exports and receipt ZIPs to Documents works on Android 8-10: the phone asks for storage permission when needed, says so plainly if it is refused, and uses dated file names so an old file never blocks a save. The receipts ZIP never overwrites one receipt with another of the same name.
- Pairing with a different computer asks first if proposed edits for the previous computer would be discarded, and says how many were discarded.
- Internet (relay) and Tailscale sync stay switched off in this version; pairing and unpairing clear any leftover remote address.

## 2.8.1 (sequence 61) - Trusted Windows maintenance

- Saved receipt review can retry local OCR on a selected area of the original photo; the photo, shared bill links and ledger stay unchanged, and whole-document payment/estimate warnings survive the crop.
- Unreadable receipts leave unknown fields blank; Review later saves nothing and manual entry remains available.
- Construction Stock shows verified measurements before a cost is linked, labels whole-stage rates, previews issue corrections with before/after impact, and opens the original expense or supplier bill from linked rows.
- Quick Add keeps its draft through More details until an explicit save; Needs Attention keeps keyboard focus and return focus; invalid report dates remove the stale PDF preview.
- Backup Restore handles long Windows paths; Merge counts identical records as already here while genuine differences remain conflicts.
- No schema change (data format 13). Public verification and Windows Sandbox 2.8.0 -> 2.8.1 PASS.

## 2.8.0 (sequence 60) - Construction stock and stage costs

- Plot expense entry can record stock bookings, actual deliveries or direct stage costs. Stock reserved for a stage is charged only when issued.
- Construction Stock tracks batches, transfers, count adjustments, purchase rates, stage costs and confirmed quotation drafts. These stock and quotation actions do not create register payments.
- Data format 13 adds linked construction tables. Verified backup Replace preserves the whole book; Merge preserves matching construction timelines with their original purchase links and rejects conflicting timelines.

## 2.7.29 - Restore and Merge undo safety fixes

- Restore now checks the fingerprint of an existing receipt file of the same size. A damaged file is replaced by the verified backup bytes instead of being kept while Restore reports success.
- Undo of a Merge restore that took the backup version of an entry now puts back its discount, supplier, quoted-rate basis and plot-cost classification along with the amount.

## 2.7.26 (sequence 53) - Data safety and accounting fixes

- Payroll and Stock Count: adding an employee, entry or item no longer replaces the existing ones; a page that cannot read its data saves nothing, and the computer refuses a save that would remove existing records. Every earlier version is in History.
- A bill or invoice edited a second time is posted at the right amount; archiving an unpaid bill or invoice removes it from what is owed.
- Head budget 'near' warning only at 90%; Project Report subtracts unclassified refunds.
- Stock Count buttons work; Payroll refreshes after saving; part payment retries after a duplicate warning; one refund per receipt is said plainly.

## 2.7.25 (sequence 52) - Review fixes

- Ask: amount questions such as "november total kya hai" or "how much did I spend on steel" give the exact total again.
- An update downloaded while KharchaBook is open shows its notice; the notice never removes an Undo message.
- Voucher chip searches the voucher number; payroll and stock messages are no longer blank; Cash & Bank transfers can go to the first account; Party Ledger has "All types"; removing the backup password asks first.
- Closing Ask stops the AI answer; dark-mode warning tags are readable; on a phone browser the keyboard no longer hides forms.

## 2.7.24 (sequence 51) - Audit fixes

- Backup Merge also brings stock, payroll, money received, project estimates and customer estimates from the backup. It only adds; nothing on this computer is changed.
- Tidy up suggests a separate Farm head for farm costs (Losan, cattle feed, minerals, fertilizer, plough, chara, wanda).
- A bill whose payment entry was changed or deleted explains that cash still counts the payment and what to do.
- The accounting guide answers 12 more kinds of questions (money owed, customers, contractors, opening, vouchers, backup, phone, payroll, stock, budget, undo).
- Paid to typed on this computer now shows on the phone (Android 1.0.16).

## 2.7.23 (sequence 50) - AI answers checked on this PC; Tidy up words

- AI answers are now short, clear English (at most 3 sentences). An unclear answer (another script, or repeating itself) is stopped and the built-in guide is shown.
- Downloading a model also downloads the AI engine it needs; the AI screen says the next step.
- The AI engine always closes when KharchaBook closes.
- Tidy up suggests heads for Losan, Cows Minerals, Fertilizer, Maali/gardener, Hal Tractor Plough and store items.

## 2.7.22 (sequence 49) - Receipt reading fix

- Reading a receipt photo no longer offers the bill number (for example "Bill No 7781") as the amount when it is the biggest number on the receipt; the real total is offered.

## 2.7.21 (sequence 48) - AI assistant and grouped Project Tools

- Settings > AI assistant: checks this PC and recommends a model; one AI folder chosen once; existing model copies are checked and used, never downloaded again; downloads only on click, can be stopped and resumed; nothing is deleted unless you choose Delete.
- Ask box accounting guide: plain answers to "advance kaise likhun", "cash ya bank?", "asset ya expense"; with a model set up, Enter gives a fuller AI answer (one answer, can be stopped, only the app's own figures). Nothing in your books changes.
- Project Tools menu grouped into six sections in two columns.

## 2.7.20 (sequence 47) - Updates download by themselves

- Settings > Software Updates > "Download automatically" (on by default): a found update is downloaded and verified in the background so it is ready to install. Installing still waits for you; your data is backed up first.
- When an update is ready, KharchaBook says so at start-up ("Install…"). A failed download is retried every hour.

## 2.7.19 (sequence 46) - People and money, bulk tidy-up

- "Paid to" in the entry form; Ask "kis ko kitna diya" shows who was paid, with agreed / left from Contractor Agreements.
- Project picture: plot price + fees + construction, by head and month, against a construction estimate; money received and what is left (a simple list, no accounting posting).
- Monthly payments can get a reminder (Recurring); nothing posts by itself.
- Tidy up / Needs Attention: dismiss several checks, mark several entries "receipt not required" (Undo); weak head guesses are not ticked.
- Needs Attention near the top of Overview; compact sample banner; one negative style on screen; a report note typed just before export is included.

## 2.7.17 (sequence 44) - Smart help while entering

- Receipt photos are read with the text recognition built into Windows: total, date, shop and bill number are offered; nothing changes until Use these.
- A note appears when an amount or rate is far from what was paid for the same item before.
- "Cement 50 bags @1250" in the description offers quantity, rate and amount.
- Settings > Smart help: each switch on or off. Offline; no AI model is downloaded.

## 2.7.16 (sequence 43) - faster, Notes, Add to Shared Bill

- Optional Note on every entry (separate from the description; searchable; synced with the phone; not printed in reports).
- Add one forgotten saved entry to an existing Shared Bill (selection bar > Add to Shared Bill > preview > Confirm). Receipt, amounts and vouchers unchanged.
- Faster start (Excel library loads on first Excel export) and faster screen changes; no white flash at start.
- F5 / Ctrl+R refresh the current screen instead of reloading the page.
- Android 1.0.13 ships alongside (Note and Add to Shared Bill on the phone).

## 2.7.15 (sequence 42) - Quiet Precision 3.0, slice 2

- One page header on every view (decorative overlines and accent full stops removed).
- Accounting summaries use the register summary pattern; date filters keep a sensible width.
- Needs Attention shows how many items each register has to review, or All clear.
- Project File: fewer nested boxes.

## 2.7.14 (sequence 41) - Quiet Precision 3.0, slice 1

- Plot register: one summary row (Total project cost, Plot acquisition with price + fees, Construction & other, Entries); register tools quieter, Add Expense leads.
- Accounts: one help text per section; tighter intro. Voucher: rate and basis side by side.
- Bank reconciliation guides to set up a cash/bank account; Payables/Receivables hide empty aging; compact empty states.
- Overview decoration removed; Settings title shown once; narrow screens: 44 px touch targets, wrapped accounting tabs, one-row form footer.

## 2.7.13 (sequence 40)

- Expense form: essentials first (Description, Amount, Category, Date, Type, Payment, Paid from); voucher, quantity/rate, discount and plot cost in one optional fold (open in Plot, folded in General, remembered).
- Accounts: sections grouped as Daily, Reports and For your accountant.
- Fixes: chosen template no longer resets; a category name typed while the list reloads is kept; Back Up Now re-enables after a background backup.
- KHARCHABOOK_DOWNLOADS override for disposable/test servers; docs/DESIGN_SYSTEM.md.

## 2.7.12 (sequence 39)

- Accounting audit fixes: stock no longer disappears or gets erased when a linked entry is deleted; contractor advances count once; Cash/Bank balance equals the trial balance; the balance sheet shows opening balances as Opening Balance Equity; aging shows the needs-review amount and an all-outstanding total; P&L unclassified is net of refunds; unreadable stock/payroll data is reported and never overwritten.
- Payroll: a payment or advance can also be added to a register (ticked by default), as one linked entry that is never counted twice.
- Screens: reversed report dates are blocked (screen and server), report Register focus is kept, browser Back asks before leaving an unsaved entry, the next voucher number is not stale, expense fields show linked errors, Trial Balance wording is clearer, labels are linked to their fields, and the Trial Balance header fits at 480px.
- Unpaid supplier bills can keep their receipt until the first real payment (PR #74); success responses are sent only after the database commit (PR #93).

## Development candidate 2.6.4 — discount draft safety

- Discarding a restored draft clears its discount type and value. Sequence 13 remains assigned to the earlier candidate; this candidate requires a new signed sequence.

## Development candidate 2.6.3 — KB-01 through KB-10

- Clarified active register date filters for exact amount searches.
- Added optional fixed/percentage discounts to expense and contractor agreement forms; the ledger records only the validated net payment.
- Added Plot construction milestones, editable site progress with photos and correction history, plus a handover chronology using existing Project File originals.
- Candidate only: packaged and signed-update certification is recorded separately in HANDOFF.txt.

# Changelog — KharchaBook Lite

## 2.6.2 (development)

- Filter and sort the register by entry creation time, independently of expense date. Show creation and edit timestamps in expense details and keep receipt access in the register.
- Explain when another register filter hides search matches. Clarify when a supporting document has been saved.

## 2.6.1

- Show Plot Purchase Price once in the register summary. Accounting calculations and stored data are unchanged.

## 2.6.0 — Android companion sync (unreleased candidate)

- Manual expense entry and edits show possible duplicates from the same register before saving. Review the date, amount and voucher, return to the draft, or explicitly save anyway. Voucher lines can still share one physical voucher.
- Register search matches exact stored amounts with or without thousands separators and decimal zeros. Text, vouchers, dates, date ranges and filtered exports still work. No changes to stored amount precision.
- Pair Phone has a high-contrast QR image and an optional two-minute PIN with confirmation on the computer.

- New `sync.py`: one sealed endpoint (`POST /api/sync`) on the existing phone-access listener for the KharchaBook Lite Android app. Every request and reply is AES-256-GCM encrypted with a per-phone key; pairing uses a one-time QR code shown in Settings › Phone Access. Phones can be removed there.
- The phone can only add entries and receipts (and fill in a blank voucher number once). It cannot edit or delete. Each write is idempotent by operation id, so retries never duplicate. Phone entries appear in History with source "phone" and the existing Undo.
- Voucher numbers: the PC reserves numbers per Plot register for a paired phone; the desktop "Next voucher" suggestion skips reserved numbers. Nothing is renumbered. Removing a phone releases its unused numbers.
- Receipts arrive in verified chunks (size + SHA-256) with a phone-supplied attachment id.
- A Replace restore raises a sync epoch so phones review entries that are no longer on the PC instead of replaying them.
- Additive tables `sync_ops` and `sync_vouchers` are created on first use. SQLite schema stays 5 and backup format stays 2. Paired-phone keys are kept in settings.json (DPAPI-protected), never in backups.
- The PC can relay signed Android update files placed in `<data>/AndroidUpdates`; the phone verifies them itself.

## 2.5.2 — Project File and handover maintenance

- Project File keeps entries without receipts visible in voucher order and distinguishes them from attached bills. Search can combine the project name with a voucher or document type. A voucher search for V2 excludes V20.
- Project File and Bill Book use the same natural voucher order. Handover PDFs identify their supporting appendix and keep one set of signature lines on the overview.
- SQLite schema 5 and backup format 2 are unchanged.

## 2.5.1 — Excel import date and duplicate fixes

- Import preview flags matching signed amounts on a reversed day/month for review, preserves genuine Excel calendar dates across display formats, and stops blank-date carry after an unresolved source date. Preview shows the cell format and interpreted calendar date.
- Import flags a changed amount for review when the date, voucher, description and direction match. Stale duplicate reviews require a fresh preview before any newly importable row can be added. Comparison amounts show the sign of existing adjustments.
- SQLite schema 5 and backup format 2 are retained from 2.5.0. No historical transactions were edited.

## 2.5.0 — master quality candidate

- Conservative, count-aware import classifications; explicit ambiguous dates, safe blank-date carry and formula/DrCr validation; atomic commit revalidation/replay protection; preserved Undo Import.
- Fixed nonfinite/zero quantity validation, exact decimal unit rates, General opening Excel round trips and order-dependent transfer duplicate counts. No historical records rewritten.
- LAN authentication transport tests now reach the real listener; production security gates unchanged.
- Confirmed single-register Bulk Delete with safety backup and entire-operation History Undo.
- Preserved Print Bills: voucher index, A4 originals, multipage PDFs, explicit missing/duplicate references, combined ledger report.
- Project File: independent supporting papers, optional expense links/reused receipt storage, backups/history and composed final handover. Additive schema 4→5 metadata only; existing financial/receipt data retained.
- Unicode original download names and safe native save names; normal client disconnect handling; build version consistency and existing dependency inclusion.
- Release/hardware/legacy-fixture gates remain open; see consolidated tracker.

## 2.4.0 — 11 Nov 2026 — Selection, search and filtered exports

Data format 4 (unchanged) · backup format unchanged · **no migration**. The existing `unit` column, unused until now, stores optional units. Full Excel export is unchanged.

### Added
- **Selection bar:** you can select Amount or Qty cells by click, drag, Ctrl-click, Shift-click, Shift+↑/↓ or Ctrl+A. On a phone, long-press an entry and then tap more entries.
  - The bar shows Sum, Average, Min and Max. Debits count as negative.
  - Click any figure to copy it. Ctrl+C copies the values.
  - Esc or ✕ clears the selection.
  - All of this is read-only.
- **Quantities by unit:** quantities are only added within the same unit (bags with bags, never bags with tons).
  - Entries without a unit are listed separately.
  - Historical Qty 1 entries with no rate and no unit are labelled "unverified Qty 1". They are never counted and never rewritten.
- **Optional unit entry:** you can type "50 bags" in any Qty field (quick entry, expense sheet, voucher lines and inline edit). A plain number still works as before.
- **Summary by Category** (ledger ⋯ menu, or Summary on the selection bar) shows entries, amount, quantity per unit and average rate by category › sub-category. It is read-only, and Copy Table pastes into Excel.

### Improved
- **Search:**
  - Words match description, voucher, category and sub-category.
  - A comma or `|` searches alternatives ("gera, gaira", "brick, bricks"). Variants are never merged.
  - A number such as `72,500` finds that exact amount.
  - The footer shows "Filtered total · N of M entries", separate from the selection total.
- **Exports:**
  - When a filter is active, Excel and PDF ask whether to export the **Filtered** entries or the **Full register**.
  - A period export starts with one *Brought forward* balance row. It is not an expense and has no Qty, Dr or Cr.
  - The closing balance now matches the register (previously the earlier entries were left out of the running total).
  - Search exports list only the matching entries with their own total, and are labelled *filtered*.
- **Phone register:** "Show earlier entries" loads older history in steps.
- **Dates:** after you change an entry's date inline, the list is re-sorted immediately.

## 2.3.1 — 10 Nov 2026 — Audit refinements

Data format 4 (unchanged) · backup format unchanged · no migration. Full audit in `docs/AUDIT_REPORT_2.3.1.md`.

### Fixed
- **Pressing Enter / Ctrl+Enter twice quickly no longer saves the same expense twice.** This affected Quick Entry, the expense sheet, multi-line vouchers and the dashboard Quick Add.
- **Default date:** "last used date" now applies only on the same day. With KharchaBook left open overnight, new entries default to today, not yesterday or the previous month.
- **Day / month change:** when the calendar day changes, the view refreshes once (never while you're typing or have a form open), so "This month" and the default dates follow.
- **Notifications:** they use the full width of the window. They were limited to half the width and cramped on phones.

### Improved
- **Unsaved entry recovery:** a half-typed New Expense that was dismissed by accident (or lost when the window closed) is offered once next time, with a Discard option. Only the fields are kept, never attachments; drafts are never saved as transactions and expire after 7 days.
- **Possible-duplicate notice:** after saving an entry with the same date, amount and description as one already in the register, a "possible duplicate" notice with Undo appears. The entry is always saved.
- **Reports:** the period list includes every earlier month that has entries.
- **Backups:**
  - **Verify** next to each backup does a full test restore in a temporary folder. Your data isn't touched.
  - Each destination shows how many automatic backups it holds and their size.
  - New *Keep* options: 5 and 20.
- **Receipts:** files added on the PC keep their original bytes unless *Compress photos* is ticked. Phone photos are still compressed by default. Replace no longer re-compresses on the PC.
- **Amounts:** typing decimals shows "Saved as Rs … (whole rupees)".

## 2.3.0 — 10 Nov 2026 — Bills & receipts

Data format: **4** (was 3). The upgrade only adds an `attachments` table; existing data isn't changed. Backup format: **2** (receipts included); encrypted backups use format 3 (streamed).

### Attach bills and receipts
- Attach JPG, PNG, WEBP photos and PDF files to any expense, several per entry. Attaching is always optional and doesn't slow ordinary entry.
- **New and edit:** a **Bills & Receipts** section at the bottom of the expense sheet shows the attachment count, thumbnails, file name and size, View, Download and Remove.
  - Files are previewed before upload and uploaded when you press Save.
  - You can drag and drop files onto it on the PC.
- **Remove:** asks for confirmation inline in the tile, without a separate dialog. You can then Undo, or restore the receipt from Recently Deleted for 30 days.
- **Replace:** done from the viewer. The old file goes to Recently Deleted.
- **Register:** a 📎 paperclip with a count appears on entries that have receipts. Clicking it opens the viewer. The row menu has **Bills & Receipts…**.
- **Viewer:** full-screen image or PDF, with "1 of 3" navigation (←/→), **Original size**, **Download** (saved to Downloads, with Show in Folder), Replace and Remove. Esc closes it.
- **Phone over Wi-Fi:** **Take Photo** opens the camera through the browser's file capture (it doesn't rely on getUserMedia, so it works over the LAN's plain HTTP). **Choose File** picks images or PDFs.
  - You can take or choose several photos per entry and preview them before upload.
  - Optional **Compress photos**: long side up to 2,400 px, JPEG 85 %, used only when it saves at least 10 %. Receipts stay readable.
- **Export Receipts (ZIP):** from the register's ••• menu, for the whole register or the current date range. Files are named by date, voucher and description.
- **PDF statement:** optional "Mark entries that have receipts". It is off by default; receipts are never embedded in the PDF.
- **Settings › Data & History › Bills & receipts:** shows storage used and **Check Receipts** (SHA-256 verification of every file). You can remove records whose file is missing.

### Storage and security
- Files live in `<data>\Attachments\aa\<sha256>.<ext>`, managed by KharchaBook.
  - Names are content hashes, so names can't collide, uploaded file names can't create unsafe paths, and the same bill attached twice is stored once.
  - The original file's location is never needed again.
- Every attachment has a permanent random ID linked to its expense.
- **Checked on upload:**
  - real file type from the content, never the extension;
  - images fully decoded, with a decompression-bomb guard (60 megapixels maximum);
  - PDFs must be complete; files with launch actions or JavaScript are refused;
  - 25 MB per file and 30 files per entry.
- **On disk:** files are written to a temporary name, flushed to disk, checked with SHA-256, then renamed into place before the record is committed.
- **When viewing:** files are served with nosniff, a same-origin resource policy and (for images) a sandbox CSP.
- **Phones** must be signed in to view or upload. Checking, cleaning, Download to PC and receipt export are PC-only.
- **Deleting an entry** keeps its receipts. Restoring the entry brings them back.
- **Cleanup at start-up:** removals older than 30 days are purged, and files nothing refers to are deleted only after 2 days.

### Backups, transfer and restore
- **Every backup, Google Drive copy, transfer file and safety copy includes the receipts.**
  - The database snapshot is taken first, then each referenced file is copied while its SHA-256 is checked.
  - A missing or changed file **fails the backup with a clear message**. It is never reported as a success.
  - Free space is checked first; files are written as `.part` and the ZIP is read back.
- Encrypted backups are now streamed in 4 MB AES-256-GCM chunks, so large receipt collections don't need much memory. Truncated or reordered data is detected. 2.2 encrypted backups still open.
- **Restore and inspect:**
  - every receipt is unpacked and its SHA-256 checked;
  - damaged, incomplete or truncated backups are refused before anything changes;
  - the preview shows the receipt count.
- **Replace** copies the files first, then the data that refers to them.
- **Merge:**
  - matches receipts by their permanent ID, so merging the same file again adds nothing, and files are deduplicated;
  - receipts added on the other PC to entries that already exist here come across too;
  - Undo removes receipts added by the merge.
- **Older backups:**
  - 2.2 backups (format 1, no receipts) restore as before;
  - a backup made by 2.2 *after going back from 2.3* has receipt records but no files. Receipts already on the PC are kept; the others are dropped from the list, so nothing points at a missing file.

### Other
- Fixed: the amber "Not backed up yet" label didn't have enough contrast in the light theme.
- The release tool now publishes with the current data format by default.

## 2.2.1 — 10 Nov 2026

Data format: 3 (unchanged). This is the first release delivered through the signed automatic update system.

### Fixed
- **Description column:** long descriptions now wrap inside the column, including text with no spaces. Each row grows to fit, and the register no longer scrolls sideways (checked at 1456 px and 1100 px wide).
- **Editing a description in the table:** double-click now shows the whole text in an editor that grows with it. Enter still saves, Esc cancels and Tab moves to the next field, as before. Pasted line breaks become spaces.

### Unchanged
- Data, settings, all other features and the Excel export. Excel output is compared cell by cell before and after the update and against v1.

### Tests
- Unit tests that modelled "2.2.0 sees 2.2.1" now pin the app version at 2.2.0.

## 2.2.0 — 10 Nov 2026

Data format: **3** (was 2). The upgrade only adds things. 2.1 can still open and write a 2.2 database after a rollback (tested).

### Desktop window
- Opens maximized the first time, with the taskbar still showing. After that it remembers its size, position and whether it was maximized.
- A window that would open off-screen (for example after a monitor was unplugged) is moved back onto the largest display.
- Only one copy runs. Opening it again brings the existing window to the front.
- No browser behaviour: the right-click menu, file drops and browser shortcuts (Ctrl+P/S/U and similar) are turned off. Ctrl+F searches and Ctrl+N adds an expense.
- Edge runs with its own profile and high-DPI awareness. The database is checkpointed when you close the app.

### Categories
- Fixed default lists for plot/project registers and for general/home registers, plus your own categories.
- New Settings › Categories screen: add, rename (optionally renaming past entries too, with undo), reorder, turn categories on/off, and delete categories that have never been used.
- Optional sub-categories, for example Material › Cement.
- Duplicates are refused within a register type and parent, ignoring capital letters.
- "Fixed categories only" mode: entries from the PC and phone must use the list. Imports and restores are never blocked.
- New category picker: search, recently used categories first, and a suggestion from the description.
- History is never reclassified silently. During the upgrade every category already in use is added to the list as it is (for example a custom 2.1 category "Guard Salary").

### Backups
- Two destinations, This computer and Google Drive, can run together. Each has its own on/off switch, folder, status and number of copies to keep.
- One verified SQLite snapshot is written to each destination as follows: check free space, write to a temporary `.part` file, fsync, read it back and check SHA-256, then do an atomic rename and remove old copies.
- If one destination fails (USB unplugged, Drive not running), the other still completes. The failed one is retried after 5 min, 15 min, 1 h, then 3 h.
- **A missing folder is no longer re-created silently.** Before, a backup could create a fresh local folder in place of a Drive or USB folder that wasn't available.
- Schedule: hourly, daily, weekly or off, plus "when closing KharchaBook" (only if something changed) and Back Up Now. Two backup jobs never run at the same time, and backups run in the background.
- Google Drive status is honest. The app only says "saved in your Drive folder", "waiting", or "upload can't be confirmed". It never claims a backup was uploaded.
- Optional password protection for backups (AES-256-GCM, key derived with scrypt), chosen per destination and for transfer files. The password is stored protected by Windows (DPAPI) for this Windows user only.
- 2.1 backup settings are migrated automatically. A cloud folder moves to the Google Drive slot; any other folder stays as "This computer".

### Transfer between PCs
- Merge preview, now with a choice for each entry changed on both PCs (keep this PC's version or take the backup's), plus a default for the rest.
- The result screen shows counts: added, updated, already there, duplicates skipped, deleted here (not brought back), conflicts kept, and categories added.
- Categories and app preferences travel with the data. Settings that belong to one computer never do: window size, backup folders, phone access, update source, backup password.
- Encrypted transfer files ask for the password before showing the preview.
- Merging the same file again changes nothing (tested).

### Software updates (new)
- Signed updates from an update folder (for example a shared Google Drive folder). An HTTPS source is also supported, with the same signatures.
- Stable and Beta channels, release notes, download progress, and nothing is installed without your permission.
- Ed25519-signed manifest. The installer is checked by size and SHA-256 after being copied into a private folder, and checked again just before it runs.
- Refused: unsigned, tampered or wrong-key manifests; changed installers; older versions (no downgrades); replayed older manifests; releases that need a newer data format than the app supports.
- Installing: a verified pre-update backup, a silent install, then the app re-opens. If the installer fails, the current version re-opens and the failure is reported. You can roll back to the previous version.
- New `packaging/release_tool.py` (keygen / publish / promote / withdraw / verify) and an administrator guide.

### Faster entry
- Quick entry has a category picker and a Rate field. Qty × Rate fills in the amount, and recent descriptions fill in the category, sub-category, rate and amount.
- New preferences: what Enter does (save, or move to the next field), the default date (last used or today), and row density (comfortable or compact).
- The recent-descriptions list opens when you click or press ↓. It no longer pops up by itself when a form opens.
- Keyboard flows from 2.1 still work. In vouchers, Enter in Qty jumps to Amount, and Tab reaches Rate.

### Phone access
- Connection status, a Test Connection button and step-by-step troubleshooting.
- Phone sign-ins expire after 30 days unused and 90 days at most. Admin actions remain PC-only.
- If the PC's Wi-Fi address changes, the listener moves to the new address.

### PDF reports
- New one-page executive summary that always fits on one page (tested with 23 and 3,000 entries).
- Optional notes on a report and an optional header line.
- Voucher groups and the total row are kept together across page breaks.
- Sub-categories appear in statements.

### Excel
- **Export is unchanged** and checked cell by cell against the original v1 output:
  - Plot register: `Date | Voucher no. | Discription | Qty | Dr | Cr | Total Amount`
  - General register: `DATE | DISCRIPTION | AMOUNT | TOTAL`
- Import guesses categories per register type and never imports the running-total column as an expense.

### Fixes
- Write requests now answer only after the data is committed (fixes a rare race seen in tests).
- Undoing a batch now also reverts updates and category renames.
- Accessibility: two colour-contrast issues fixed. 0 WCAG 2.1 AA violations across 11 screens in light and dark themes.
- Category picker labels were greyed out by a CSS rule meant for hints. Fixed.

## 2.1.0
Quality and security update: CSRF and DNS-rebinding fixes, phone access with passcode, backups, transfer, import, history and recovery, onboarding, rollback. See `AUDIT_AND_TEST_REPORT.md`.

## 2.0.0
Apple-style redesign and Windows installer. The original Excel layout is kept.

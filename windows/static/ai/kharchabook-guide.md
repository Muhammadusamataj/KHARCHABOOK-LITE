# Diwan-e-Hisaab guide for the AI

The AI reads this guide. For each question Diwan-e-Hisaab picks the closest sections and gives them to the AI.
Rules for writing it:
- Write only what the app really does, using the names on its screens.
- Each section starts with `## Title`, then a `Keywords:` line (English and Roman Urdu words people type), then plain text.
- Keep a section under about 120 words.
- The owner can add their own notes in "AI notes.txt" in the data folder (Settings › AI assistant › Your notes for the AI). The AI reads those notes too.

## What Diwan-e-Hisaab is
Keywords: kharchabook, app, kya hai, what is, about, offline, purpose, kaam
Diwan-e-Hisaab records the spending for building a house in Pakistan.
- It works offline on this PC, and this PC keeps the main copy of the books.
- Each project or plot has its own register. Each expense goes under a head (category), and the money comes out of the "Paid from" account (cash or a bank).
- Diwan-e-Hisaab posts the accounting entries by itself and keeps every change in History.
- The AI can explain things, but it never saves or changes an entry.

## Main screens
Keywords: screen, menu, sidebar, overview, registers, accounts, reports, needs attention, kahan, where, navigation
The left sidebar has these screens:
- **Overview** (key 1): the whole picture.
- **Registers** (key 2): one register per project or plot.
- **Accounts**: the accountant's books.
- **Needs Attention**: things to check.
- **Reports** (key 3).
- **Recently Deleted**: deleted entries and registers.
- **Settings** (key ,).

**Ask** (Ctrl+K) answers questions about your spending from your own entries.

## Registers
Keywords: register, ledger, plot, project, naya register, new register, khata, edit register, opening
A register holds all expenses of one plot or project.
- Make one with the new register button on Registers. Change its name, type or opening amount in Edit Register; for a plot the opening amount is the plot price.
- Deleting a register moves it, with all its entries, to Recently Deleted. You can bring everything back from there.

## Adding an expense
Keywords: expense, entry, new entry, add expense, kharcha likhna, kharcha kaise likhun, entry kaise, form, fields
Open the register and add an expense. The form has these fields:
- Date, Description and Amount (Rs).
- Expense head (category), and Qty and unit, for example 100 bags or 2 ton.
- Rate.
- Paid from (cash or bank) and Paid to (the supplier or person).
- Voucher (bill number), and an optional discount and note. On a Plot the voucher is filled for you: the same date as your last entry keeps its voucher (a week's entries entered together share one), a new date gets the next number (V12 then V13). You can change it.

You can attach a photo or PDF of the bill. Smart help suggests the head and other fields while you type; nothing is saved until you press Save.

Payment status (Paid / Unpaid) is only a marker: the entry stays in the register and the total does not change. Change it from the entry form or the row menu. It does not create a supplier bill or touch Construction stock.

## Heads (categories)
Keywords: head, category, konsa head, kaunsa head, kis head, which head, material, labour, misc, categories
A head is the category of an expense, such as Material, Labour, Transport, Registry/Fees or Utilities. Pick the head by WHAT you paid for, not who you paid:
- cement, steel and bricks are Material;
- mistri and mazdoor wages are Labour;
- fees and stamp paper are Registry/Fees.

If you are unsure, use Miscellaneous and fix it later in Tidy up; the amount does not change. Settings › Categories manages the list of heads.

## Cash or bank (Paid from)
Keywords: cash, bank, paid from, jazzcash, easypaisa, cheque, wallet, account, kahan se diya
"Paid from" says where the money came out of: Cash in hand, or a bank or wallet account.
- The expense head stays the same; only the money side changes.
- If you do not choose, the register's default is used, and Needs Attention reminds you.
- Bank Reconciliation (Project Tools) matches entries with the bank statement.

## Paid to and suppliers
Keywords: paid to, supplier, kis ko diya, party, dukandar, vendor, supplier history, party master
- "Paid to" is the person or shop you paid. Ask can then show who was paid how much ("kis ko kitna diya").
- Project Tools › Supplier History shows one supplier's purchases.
- Accounts › Party Master and Party Ledger keep each party's record for the accountant.

## Advance to a contractor
Keywords: advance, peshgi, pehle diya, contractor advance, thekedar advance
An advance is money paid before the work is done.
- Record the payment as usual, with the head for the work (for example Labour).
- Link it to the contractor in Contractor Agreements as an advance. The agreement then shows paid and remaining.

## Contractor agreements
Keywords: contractor, theka, thekedar, agreement, quote, quotation, rate, certified work, remaining
Project Tools › Contractor Agreements keeps each contractor's agreed amount or rate (gross agreement, optional discount), and the advances and payments linked to it, so you can see paid and remaining.
- Each payment is still saved as a normal expense, with the head for the work.
- A quote is not a payment.
- Diwan-e-Hisaab does not know market rates. To check a price, compare 2-3 quotes from your area.

## Money you owe (payables)
Keywords: payable, payables, unpaid, udhaar, udhar, baqi dena, owe, credit pe, part payment, bill baqi
Money you still owe a supplier is a payable.
- Open the register, then Project Tools › Payables. Add the bill (supplier, amount, due date) and use Record payment each time you pay. It shows what is paid and what is left.
- Ask "baqi kitna dena hai" to see everything still to pay.

## Money owed to you (receivables)
Keywords: receivable, receivables, customer, client, invoice, lene hain, wasooli, buyer, credit note
Money someone owes you, such as a buyer or client, is a receivable.
- Project Tools › Receivables records the invoice and each amount received, and shows what is still due.
- Credit Notes reduce an invoice.

## Refunds and returns
Keywords: refund, wapas, return, returned, adjustment, minus, paise wapas
Money that came back, such as returned material or a refund, is saved as an Adjustment in the same register.
- It is subtracted from the total.
- The original entry stays as it was.

## Multi-line voucher and printing bills
Keywords: voucher, bill number, multi-line, multi line, parchi, slip, print bill, pdf bill
- The voucher number is the number on the bill or your own slip; it helps you find the paper later.
- For one bill with several items, use Project Tools › New Multi-line Voucher.
- Print Bills (PDF) prints the vouchers.

## Receipts and bill photos
Keywords: receipt, photo, picture, scan, bill photo, attachment, tasveer, zip, receipts
- Attach a photo or PDF of the bill to an entry. The original file is kept as it was.
- Export Receipts (ZIP) in Project Tools saves all the receipts of a register.
- On the phone, the camera can read the amount and date from a receipt. Check them before saving.

## Budgets and the project picture
Keywords: budget, estimate, kitna lagega, project budget, head budget, project picture, money received, funds, paise aaye
Project Tools has two budget screens:
- **Project Budget**: what you plan to spend on the whole project.
- **Head Budgets**: what you plan to spend on each head.

Project Report and the project picture compare the plan with what you have spent. Money received records who gave money for the project.

## Schedule, site diary and photos
Keywords: schedule, milestone, diary, site photo, progress, timeline, kaam kab, handover
- A plot register can keep milestones with target dates, a site diary and site photos.
- These are not money entries. The handover PDF can include the timeline.

## What a stage used and cost (stage search)
Keywords: raft, lean, foundation, stage cost, stage ka kharcha, kitna material laga, sub-stage, search stage
In a Plot register, type a stage or sub-stage name in the search box, for example raft, lean or foundation. A card shows each material used there with its quantity, the total cost, and the split into stock issued, direct material, labour, transport and services. Typing the main stage (foundation) adds up all its sub-stages and lists each one; press a sub-stage to see only that one. The figures come from Construction Stock; searching saves nothing.

## Books Assistant (Hisaab Saathi): talk about a Plot
Keywords: books assistant, assistant, hisaab saathi, baat karo, bori aayi, lagi, laga, raft, lean, mistri ko diye, labour, kya missing hai, stock kitna bacha, english
In a Plot register press Books Assistant and write what happened, in Roman Urdu or English, for example "130 bori cement aayi, 60 lean pe lagi" or "paid the mason 25,000 for raft". It answers in the language you last wrote in.
- It shows a draft, one line at a time, and asks when something is unclear (ton or kg, which purchase, which stage). Nothing is saved until you press "Theek hai, save karo".
- It brings old register purchases into Construction Stock, records use on each stage, and adds labour with its stage.
- "Kya missing hai" (or write "meri entries check karo") lists purchases not in stock, deliveries due, stages without labour and entries that name a stage. "Theek karo" adds a fix to the draft.
- Cloud AI (Claude or Gemini, your own API key) understands better. Only your message, stage and item names, today's date and the draft lines are sent; never register entries, amounts from your books, receipts or the database. Whatever you type yourself (names too) is sent. Without a key it uses your AI server, then the built-in rules.
- Computer only, not from the phone browser.

## Books Assistant: fix what is already saved
Keywords: galat, ghalat, asal mein, bajaye, theek karo, stage badlo, stock se nikalo, delete karo, theka, thekedar, entries check karo, wrong, actually
In Books Assistant, say what is wrong in plain words (English works too, for example "gera was on compaction, not lean"):
- Wrong item: "10 kg steel asal mein binding wire thi".
- Wrong stage, or no stage yet: "gera lean ki bajaye compaction pe thi", "2 nov wala water bowser compaction ka tha".
- Wrong quantity on a stage: "raft pe steel 8372 kg laga tha, 8382 nahi".
- A wrong purchase out of stock (only while none of it is used), and delete it too: "2 nov wali bricks entry stock se nikalo aur delete karo".
- A contractor's total: "Baber ka theka excavation aur backfilling 5 lakh". His payments already in the register are added and the amount left to pay is shown.
When more than one saved line fits, it lists them and you choose. Every fix keeps the old line in History with your words as the reason; the register entry's money does not change. "Kya missing hai" also points out a stage line saved under the wrong item, labour on no stage, and payments that look like contract instalments without an agreement.

## Books Assistant: questions, weekly check, bill photo, undo
Keywords: kitna kharcha, kitna bacha, kitne diye, how much, is hafte, weekly check, bill ki photo, bill photo, wapas karo, undo, pichla rate
- Ask from your books: "raft pe kitna kharcha hua?", "cement kitna bacha?", "Baber ko kitne diye?". Nothing is drafted.
- "Is hafte ka hisaab" or "weekly check": this week's entries, stock used, stages with no labour this week, and contractor dues.
- A purchase without a price shows the last rate; one far from it is flagged. A name spelt a little differently, such as "babar", is matched to "Baber".
- "Bill ki photo": the bill is read on this PC (Windows text reading, no internet) into draft lines. After saving, the photo is attached. Handwritten bills often cannot be read.
- "Abhi wala save wapas karo" undoes the last Assistant save after you confirm, only while nothing else has changed. New entries go to Recently Deleted.

## Stock count
Keywords: stock, inventory, kitna bacha, material left, store mein, bags left, cement bags
Accounts › Stock Count tracks material in, used and left for each register, for example cement bags.
- It does not change any money total.
- The purchase itself is still saved as an expense.

## Payroll
Keywords: payroll, salary, tankhwah, employee, staff, mulazim, naukar, chowkidar, monthly wage
Accounts › Payroll keeps each employee's monthly salary, payments and advances, and shows what is still due.

When you record a payment you can also add it to a register as an expense. This option is ticked by default.

## Recurring entries
Keywords: recurring, monthly, har mahine, rent, kiraya, bill every month, repeat
- Recurring entries never post by themselves.
- When one is due, Needs Attention shows it and you confirm before it posts.
- A posted recurring entry can be undone from History.

## Asset or expense
Keywords: asset, expense, machine, furniture, generator, mixer, depreciation, tool
An expense is used up, such as cement in the wall, labour or fees. An asset is something you keep using for years, such as a generator, a mixer or a vehicle.
- For a house project, almost everything is project cost.
- If you buy a tool you will reuse or resell, ask your accountant whether to keep it as an asset. Diwan-e-Hisaab will not change it by itself.

## Plot price and registry
Keywords: plot, plot price, registry, transfer, stamp, stamp paper, dealer, acquisition, intiqal
- The plot's purchase price is the register's plot price, set in Edit Register.
- Registry, transfer, stamp paper and dealer fees are acquisition costs.
- Together with construction they make the total project cost.

## Starting in the middle of a project
Keywords: opening, opening balance, shuru, pehle se, starting balance, beech mein, already spent, purana kharcha
If you start Diwan-e-Hisaab in the middle of a project:
1. Set the register's opening amount in Edit Register. For a plot, this is the plot price.
2. Add new expenses as usual.

Opening cash, bank and other account balances go in Accounts › Opening Balances. This is best done with your accountant.

## Accounting (double entry) for non-accountants
Keywords: double entry, debit, credit, journal, trial balance, balance sheet, profit loss, chart of accounts, accountant
You do not post debits and credits yourself. Every expense you save is posted automatically: the head's expense account goes up (debit) and Cash or Bank goes down (credit).

The Accounts screen has:
- Summary
- Chart of Accounts
- Opening Balances
- Account Ledger
- Trial Balance
- Profit & Loss
- Balance Sheet
- Project Report
- Journal Corrections
- Mapping Review
- Audit Log

## Fixing mistakes and undo
Keywords: undo, delete, galti, ghalat, galat, mistake, wrong entry, recently deleted, history, change history, edit
- Every change is kept in History (Project Tools › Change History) and can usually be undone.
- A deleted entry goes to Recently Deleted on the left, where you can restore it.
- To fix a wrong posting in the accounts, use Journal Corrections. It keeps the original.
- A Plot purchase that is in Construction Stock cannot be deleted, and its amount, date and quantity cannot be edited from the register. When you try, the message offers Remove from stock: it takes that purchase out of stock (only while none of it has been used), with a reason kept in History. Then edit or delete the entry, and add it to stock again if needed.

## Needs Attention and Tidy up
Keywords: needs attention, attention, warning, check, tidy, tidy up, duplicate, duplicated, missing, clean
- **Needs Attention** lists things to check, such as entries without a "Paid from" account, possible duplicates and recurring entries that are due.
- **Tidy up** fixes heads and similar details in a few clicks.

Your entries change only when you confirm.

## Ask (questions about your spending)
Keywords: ask, search, sawal, question, kitna laga, total, head wise, is mahine, pichle mahine, ctrl k
Ask (Ctrl+K) answers questions from your own entries, exactly. Examples:
- "steel"
- "cement november"
- "head wise"
- "is mahine total"
- "kis ko kitna diya"
- "baqi kitna dena hai"

Ask shows the total, quantities, rates paid and the entries; click an entry to open it. On Enter, the AI can explain those figures or answer a general question. The AI's amounts are checked against the app's figures.

## Reports and export
Keywords: report, reports, pdf, excel, export, print, share, accountant, handover
- Reports, and each register's Export Excel and Export PDF, give printable copies.
- Project File and the handover PDF collect documents for the accountant or the bank.
- Settings › Reports & Branding sets the name and look of reports.

## Backups and moving to a new PC
Keywords: backup, back up, restore, new pc, naya computer, naye computer, computer, laptop, format, merge, data safe, data, google drive, usb
Diwan-e-Hisaab makes backups by itself. Settings › Backup & Recovery shows where and when, and can add a second folder such as another drive or Google Drive.

On a new PC, install Diwan-e-Hisaab and choose Restore:
- **Replace** brings back everything.
- **Merge** adds a backup into the book that is already open.

## Phone app and sync
Keywords: phone, mobile, android, sync, pair, qr, wifi, tailscale, bahar se, bahar, away from home
1. Pair the Android app with this PC once, in Settings › Phone Access (scan the QR code).
2. Entries made on the phone stay on the phone until you sync. When you sync on the same Wi-Fi, they arrive here. This PC keeps the main copy.
3. To sync away from home, turn on the Tailscale switch in Phone Access, then scan the QR code again.

On the phone:
- The **?** button asks the AI guide on this PC.
- **Hisab** shows totals.

## PIN lock and demo
Keywords: pin, lock, password, demo, dikhana, kisi ko dikhana, hide, hide amounts, amount chupana, raqam chhupana, chupana, chhupana, privacy, forgot pin, recovery code, windows hello
Settings › Privacy & Demo:
- **Hide amounts** (in the sidebar) keeps Diwan-e-Hisaab working but shows every amount as •••••. **Show amounts** asks for your PIN. While amounts are hidden, saving or printing a PDF or Excel file waits until they are shown.
- **Hide amounts when Diwan-e-Hisaab opens**: every start begins with the amounts hidden. It can only be changed while the amounts are shown.
- **Show demo** shows Diwan-e-Hisaab on a sample book in the same window. Your own books are never opened in the demo, and the sample is new each time.
- **End demo** (at the bottom of the demo) brings the window back to the PIN screen; your PIN opens your books.
- **Lock** (Ctrl+L) covers the window until your PIN is entered.

If you forget the PIN, choose **Forgot PIN?** on the lock screen. Then use Windows Hello or the recovery code you saw when you made the PIN.

The lock covers the app on this computer. Phones signed in through Phone Access keep working. It does not encrypt the data file.

## Software updates
Keywords: update, updates, new version, naya version, upgrade, install update
1. Open Settings › Software Updates and press Check for Updates.
2. Updates are signed. Diwan-e-Hisaab installs one only after you agree.
3. The phone app gets its own signed update.

## The AI assistant
Keywords: ai, assistant, model, ollama, server, ai server, tailscale ai, rate answer, right, wrong, teach
Settings › AI assistant offers two kinds of AI. Both explain how Diwan-e-Hisaab works and can answer general questions.
- **A model on this PC.**
- **Your own AI server**: Ollama on another computer on your Tailscale network.

How it answers:
- The AI never saves or changes entries.
- Its amounts must come from the app's figures. Amounts it cannot check are removed.
- It does not know local rates or prices.

Teaching it:
- Mark an answer Right or Wrong, and write the right answer. Ratings are saved only on this PC, and the AI uses your corrections for similar questions.
- Write lasting notes for it in "AI notes.txt" (Your notes for the AI).

## Building tips the AI may give
Keywords: construction, lenter, lintel, slab, plaster, curing, tarai, sariya, bajri, ret, cement, foundation, mistri, naqsha
The AI may give general building advice. For example:
- Curing concrete and plaster with water.
- Checking shuttering and steel before a slab is poured.
- Comparing 2-3 quotes.

Limits:
- Local rates and prices change. The AI does not know them, and you should confirm them in your area.
- For the safety of the structure (cracks, columns, slab, foundation), ask a qualified engineer.

Construction words:
- bajri = crushed stone
- ret = sand
- sariya = steel bars
- lenter = roof slab
- mistri = mason
- mazdoor = labourer
- thekedar = contractor
- dihari = daily wage

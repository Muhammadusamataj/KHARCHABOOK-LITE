# Read this first (every AI agent: Claude, Codex, OpenCode, ChatGPT, Copilot, others)

Current status as of 2026-12-11 (after 2.9.1). Update this file whenever the status changes.

## Where things are (owner decision 2026-12-07: one folder per project, under J:\DevEnv\projects; index in J:\DevEnv\projects\AGENTS.md)

| What | Where |
|---|---|
| Source: the only checkout, branch `main` | `J:\DevEnv\projects\KharchaBook\source` |
| Test and release tools (Playwright `node.exe` + `package`, work locks) | `J:\DevEnv\projects\KharchaBook\DevTools` |
| Current released files + `SHA256SUMS.txt` | `J:\DevEnv\projects\KharchaBook\Release` |
| Newest data backup only | `J:\DevEnv\projects\KharchaBook\Backups` |
| Signing keys: **never open, copy, move, print or commit; pass paths only** | `J:\KharchaBook_Keys`, `I:\kharchabook-release-signing-key.pem` |
| The app's AI model folder (used by the installed app) | `J:\KharchaBook AI` |
| **Owner's live data and installed app: never touch** | `I:\KharchaBook_Data`, `I:\KharchaBook Lite`, `C:\Users\abc\KharchaBookLite` |
| Gradle / npm caches | `J:\DevEnv` (`GRADLE_USER_HOME=J:\DevEnv\gradle`, npm `J:\DevEnv\npm-cache`). Android SDK `J:\DevEnv\android-sdk`; JDK 21 for Android builds `J:\DevEnv\jdk21\jdk-21.0.13.1+2` |

The old folders were deleted on 2026-12-07 and **must not be recreated**: `J:\KharchaBook_Dev`, `J:\kb-windows-combined`, `J:\KharchaBook_Archive`, `J:\KharchaBook_Final`, `J:\KharchaBook_Backups`, and `J:\KharchaBook` itself (moved to `J:\DevEnv\projects\KharchaBook` the same day). Older docs (HANDOFF.txt, evidence files) still name them; those references are history only.

## Rules for keeping the PC clean
- Do **not** make extra clones, copies of the source, archive folders, "safety copies" or ZIPs of old versions. GitHub (`main`, tags, releases) is the history.
- If you need an isolated tree, make a short-lived `git worktree` beside `source` (for example `J:\DevEnv\projects\KharchaBook\wt-<task>`). Push the branch, and remove the worktree when the work is merged.
- Put temp files, test homes and QA evidence under `J:\DevEnv\projects\KharchaBook\tmp\<agent>` and `J:\DevEnv\projects\KharchaBook\QA\<candidate>`. Delete them after the release is verified. Nothing goes on C: or Y: (Google Drive).
- Test only with disposable data (`tools/checks/check_all.py` makes its own folders). Never start the Android emulator.
- Claim an area before changing it: `python tools/checks/work_lock.py status`, then `claim <area> --agent <you>`, then `release` when done.
- Commit and push finished work to GitHub; never leave work only on the PC. Branch from `main`, open a PR and merge it. Delete the branch after the merge.

## Release status
- **Released (latest public):** Windows **2.9.1** + Android **1.1.1** (one release `windows-v2.9.1`, 2026-12-11, Windows sequence 77, Android code 126 / sequence 27: site tools: Stage Hisaab on the phone, rate summary + My Pages `rate`, budget alerts 80/100% (`windows/budget_alerts.py`), weekly report (`windows/weekly_report.py`, snapshot `weekly`), WhatsApp PDF share (native `KbUpdate.share`), entries without a voucher number (`windows/missing_vouchers.py`), stuck-on-phone list (sync route `phone_attention`); PR #163). Windows **2.9.0** + Android **1.1.0** (one release `windows-v2.9.0`, 2026-12-11, Windows sequence 76, Android code 125 / sequence 26: **KharchaBook is now Diwan-e-Hisaab** with the Mohr logo; only the shown name and logo changed: data folder, data file, program folder, `KharchaBook.exe`, Setup file name, Android id `com.kharchabook.lite`, protocol strings and backup folders keep the old names; Setup replaces the "KharchaBook Lite" shortcuts; register top bar in one row with menus; new Overview; phone receipts on any entry). Windows 2.8.15 + Android 1.0.24 (one release `windows-v2.8.15`, 2026-12-10, Windows sequence 75, Android code 124 / sequence 25: **My Pages**, read-only pages from the owner's words on the computer and the phone, `windows/pages.py`, `windows/pages_ai.py`, `static/mypages.js`, `android/src/core/pages.js`). Android 1.0.23 (code 123, Android sequence 24, `android-v1.0.23`, 2026-12-09: FreshBooks-inspired look on the phone: dark top bar, Home summary cards, round Add tab inside the bottom bar, `android/www/freshbooks_layout.css`). Android 1.0.22 (code 122, Android sequence 23, `android-v1.0.22`, 2026-12-09: Books Assistant on the phone, offline: words or a bill photo -> draft phone entries, last rate, names, answers, undo of the last unsynced save; `android/src/core/saathi*.js`). Windows 2.8.14 (signed sequence 74, 2026-12-09: new FreshBooks-inspired layout: dark sidebar with + New, Overview summary cards, register Status pills, full-page expense form, `static/freshbooks_layout.css`, `payables.entry_status`). Windows 2.8.13 (signed sequence 73, 2026-12-09: Books Assistant answers questions from the books, remembers rates and names, weekly check, bill photo to draft, undo of the last save, `windows/saathi_answers.py`, `saathi_bill.py`, `saathi_undo.py`). Windows 2.8.12 (sequence 72, 2026-12-09: Software Updates shows "KharchaBook official updates (signed)", address under Advanced, official address by default). Windows 2.8.11 (sequence 71, 2026-12-08: the Plot button is now Books Assistant and answers in Roman Urdu or English, the language the owner writes, `windows/saathi*.py`, `static/saathi.js`). Windows 2.8.10 (sequence 70, 2026-12-08: Hide amounts with the PIN, optional on every open, and Show demo in the same window, `windows/privacy.py`, `static/privacy.js`). Windows 2.8.9 (sequence 69, 2026-12-08: Hisaab Saathi fixes what is already saved, `windows/saathi*.py`). Windows 2.8.8 (sequence 68, 2026-12-08: PIN lock and Demo mode, `windows/privacy.py`, `windows/demo.py`, `static/privacy.js`). Android 1.0.21 (code 121, Android sequence 22). Earlier the same day: 2.8.7 (sequence 67: stage search, Remove from stock, automatic Plot vouchers) and 2.8.6 (sequence 66: Hisaab Saathi on Windows, `windows/saathi*.py`, `static/saathi.js`).
- Next free sequences: Windows **78**, Android **28**. Never reuse a signed sequence. Release titles now read "Diwan-e-Hisaab Windows X.Y.Z"; asset file names stay `KharchaBook-Lite-*` (the updater looks for them). Later phases of the PIN lock (owner-approved): online forgot-PIN (email/Google/SMS, needs a server), demo mode on Android, data-file encryption.
- Release steps: `docs/RELEASE_RUNBOOK.md`.
- Closed: PR #128 (superseded by the 2.8.4 Tailscale sync) and issue #12 (its test passes every release).
- Telemetry or collecting users' data: the owner decided to **skip** it. Do not add it.

## What to read next
`PROGRESS.md` (release history), `docs/RELEASE_RUNBOOK.md` (how to release), `docs/WORK_LOCKS.md`, `android/AGENTS.md` (Android specifics).

When the owner asks you to set up or fix their real books, first read `J:\DevEnv\projects\KharchaBook\OWNER_DATA_GUIDE.md` (private, outside git; never commit or copy its figures into the repo). It holds the owner's Plot decisions and the backup -> preview -> confirm steps for changing live data through the app's routes.

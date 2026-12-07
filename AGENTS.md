# Read this first (every AI agent: Claude, Codex, OpenCode, ChatGPT, Copilot, others)

Current status as of 2026-12-07. Update this file whenever the status changes.

## Where things are (owner decision 2026-12-07: one folder only)

| What | Where |
|---|---|
| Source: the only checkout, branch `main` | `J:\KharchaBook\source` |
| Test and release tools (Playwright `node.exe` + `package`, work locks) | `J:\KharchaBook\DevTools` |
| Current released files + `SHA256SUMS.txt` | `J:\KharchaBook\Release` |
| Newest data backup only | `J:\KharchaBook\Backups` |
| Signing keys: **never open, copy, move, print or commit; pass paths only** | `J:\KharchaBook_Keys`, `I:\kharchabook-release-signing-key.pem` |
| The app's AI model folder (used by the installed app) | `J:\KharchaBook AI` |
| **Owner's live data and installed app: never touch** | `I:\KharchaBook_Data`, `I:\KharchaBook Lite`, `C:\Users\abc\KharchaBookLite` |
| Gradle / npm caches | `J:\DevCache` (`GRADLE_USER_HOME=J:\DevCache\gradle`) |

The old folders were deleted on 2026-12-07 and **must not be recreated**: `J:\KharchaBook_Dev`, `J:\kb-windows-combined`, `J:\KharchaBook_Archive`, `J:\KharchaBook_Final` and `J:\KharchaBook_Backups`. Older docs (HANDOFF.txt, evidence files) still name them; those references are history only.

## Rules for keeping the PC clean
- Do **not** make extra clones, copies of the source, archive folders, "safety copies" or ZIPs of old versions. GitHub (`main`, tags, releases) is the history.
- If you need an isolated tree, make a short-lived `git worktree` beside `source` (for example `J:\KharchaBook\wt-<task>`). Push the branch, and remove the worktree when the work is merged.
- Put temp files, test homes and QA evidence under `J:\KharchaBook\tmp\<agent>` and `J:\KharchaBook\QA\<candidate>`. Delete them after the release is verified. Nothing goes on C: or Y: (Google Drive).
- Test only with disposable data (`tools/checks/check_all.py` makes its own folders). Never start the Android emulator.
- Claim an area before changing it: `python tools/checks/work_lock.py status`, then `claim <area> --agent <you>`, then `release` when done.
- Commit and push finished work to GitHub; never leave work only on the PC. Branch from `main`, open a PR and merge it. Delete the branch after the merge.

## Release status
- **Released (latest public):** Windows **2.8.5** (signed sequence 65) and Android **1.0.20** (code 120, Android sequence 21).
- **On `main`, not released yet:** Windows **2.8.6** (sequence 66 reserved), with the UI audit, the Stock save fix, Payroll edit/inactive/remove and phone layout fixes. Android changes since 1.0.20: the Offline-notice-after-Refresh bug fix, dates shown as "10 Nov 2026", and layout fixes. They ship as **1.0.21** (code 121, sequence 22). Merged in PR #137. Full `check_all --full` on 2026-12-07: 131 PASS, 0 FAIL.
- The owner wants **one combined release** (Windows 2.8.6 + Android 1.0.21) built from `main`. Follow `docs/RELEASE_RUNBOOK.md`. Never reuse a signed sequence: the next free ones are Windows 66 and Android 22.
- Done 2026-12-07 (in main, ships with the combined release): Construction Schedule milestone scroll (PR #139); Android Settings pairing buttons full width and the register search hint fits on phones.
- Closed: PR #128 (superseded by the 2.8.4 Tailscale sync) and issue #12 (its test passes every release).
- Telemetry or collecting users' data: the owner decided to **skip** it. Do not add it.

## What to read next
`PROGRESS.md` (release history), `docs/RELEASE_RUNBOOK.md` (how to release), `docs/WORK_LOCKS.md`, `android/AGENTS.md` (Android specifics).

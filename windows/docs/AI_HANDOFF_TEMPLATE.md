# Session handoff template (fill in chat or in a dated note after each task)

Use this format so **Claude, Gemini, Codex, ChatGPT or any next AI** can pick up the project without asking the owner to retell the history. Never invent a passed test, release signature or completed user acceptance.

```
Project: KharchaBook Lite
Repository version / schema: ______ / ______
User request & approved scope: ______
Relevant files/functions read: ______
Existing functionality reused: ______
Changes made (files + reasons): ______
Financial/data implications: ______
Database migration? If yes, backup/rollback evidence: ______
Tests ACTUALLY run (command, environment, result): ______
Tests NOT run / limitations: ______
Release status & artifacts (if authorized): ______
Data/vouchers/Excel/receipts/backups/update compatibility: ______
Next action and any explicit owner decision needed: ______
```

**At the start of a fresh AI conversation**, attach the latest `KharchaBook_Lite_vX.Y.Z_Source.zip` with this documentation and say:

> This is the KharchaBook Lite project. Start with `AGENTS.md` and `docs/CURRENT_STATUS.md`, follow all linked project rules, inspect existing code before proposing changes, and preserve the original Excel/V# accounting workflow. My task today is: [one sentence]. Do not rebuild working features; deliver only what I specifically ask for.

When a new version ships, place these documents into the **new** Source ZIP and update `docs/CURRENT_STATUS.md` and `CHANGELOG.md`. The archive is the portable memory; simply switching AI providers does not automatically share these files.

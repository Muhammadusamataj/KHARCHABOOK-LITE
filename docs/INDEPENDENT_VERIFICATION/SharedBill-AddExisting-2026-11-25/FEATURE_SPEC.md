# Add to Shared Bill — approved flow and implementation scope

**Owner approval:** recorded 2026-11-25 in Issue #91 conversation.  
**Branch:** `opencode/shared-bill-add-existing-20261125`  
**Base:** `origin/main` `15c906e` (Windows 2.7.14, QP3 slice 1).
**Android parity commit:** `94a2516` on the same branch, after desktop verification.
**Live data:** untouched.

## Owner-approved flow

1. The forgotten, already-saved entry is selected alone in the register.
2. The selection bar offers **Add to Shared Bill** only when that entry is not already grouped.
3. The picker lists active Shared Bills in the same register with bill name, date, current item count, current total and receipt name.
4. The read-only preview shows the original items, the new item marked **NEW**, the updated 4-item total and the unchanged original receipt.
5. **Confirm Add** appends the saved entry id to the existing group metadata.

## What the implementation changes

| Layer | Change |
| --- | --- |
| `windows/purchase_groups.py` | `validate_member_add()`, `preview_add()`, `add_existing_member()`, `list_active_for_register()`; `summary()` optionally includes preview-only ids. |
| `windows/app.py` | `GET /api/purchase-groups`, preview via `GET /api/purchase-group/<gid>?ledger=&preview_expense=`, `POST /api/purchase-group/<gid>/add-existing`. |
| `windows/static/analysis.js` | One selection-bar button, shown only for a single ungrouped entry. |
| `windows/static/attach.js` | Bill picker, exact preview sheet, confirm handler and viewer refresh. |
| `windows/sync.py` | Four additive sealed routes: `sb_list`, `sb_entry`, `sb_preview`, `sb_add`; op-id replay protection on the write. |
| `android/src/core/sync.js` | Thin wrappers for the four sealed routes. |
| `android/src/main.js` | Confirmed-entry-only picker, exact preview sheet and Confirm action. |
| `android/www/app.css` | Minimal picker/preview styling. |
| `android/test/run.mjs`, `android/test/screens.mjs` | Real-server sync and Edge UI coverage of the new flow. |

Desktop production diff: 4 files, 159 insertions, 4 deletions.
Android parity commit: 6 files, 201 insertions, 2 deletions.
No schema, version, packaging, native Java, signing or release-feed file was changed. `android/www/app.js` is generated and gitignored; no signed APK was produced.

## Hard invariants

- Group `id`, `ledger_id`, `date`, `voucher`, `batch` and `attachment_id` stay unchanged.
- Original expense ids stay in order; only the new id is appended.
- No expense, journal, journal line, payment, payable or attachment row is created or deleted.
- Original receipt remains the same group-owned attachment; a receipt on the new entry stays on that entry.
- Register total and row count do not change; the shared-bill clip appears on the new member.
- Retry with the same id is an idempotent replay: no second history event, no duplicate member.
- An entry cannot belong to two active Shared Bills.
- A preview or a failed validation writes nothing.
- Bill-less groups remain supported; a bill can still be linked later.

## Android-specific invariants

- The phone keeps no group table and writes no local row, voucher, amount or receipt for this flow.
- The phone action appears only on a confirmed, queued-free entry; Windows re-validates everything.
- The preview is returned by Windows from the same `purchase_groups` helpers used by desktop.
- Confirm sends one generated op id; retrying that Confirm returns the stored result with `replayed: true`.
- No native Java, Android version, versionCode, keystore, signed APK or update feed is changed.

## Out of scope

- No version bump, installer, signed update or public release in this change.
- No physical-device acceptance, install, camera/receipt gesture or in-place update check.
- No live data, original receipt, installed app or production backup was touched.

# KharchaBook Lite Android — AI collaboration contract

**First, every time (owner rule, 2026-12-02):** read `docs/WORK_LOCKS.md`. Claim your area with `python tools/checks/work_lock.py claim ...` before changing anything, never work in another agent's folder, and run `python tools/checks/check_all.py` (`--full` before a release) before any merge.

Start here. Then read `README.md` and, in the Windows source, `AGENTS.md`, `sync.py` (module docstring) and
`docs/QUALITY_TRACKER.md` (section "2.6.0 Android companion sync").

## FEATURE FREEZE (owner, 2026-11-24)
**No new features.** Only bug fixes, verified UI/UX fixes inside existing screens, tests and docs. Read the repository-root `docs/FEATURE_FREEZE.md` before any work: it lists what is allowed, who is fixing what, and which files are reserved.

## Rules that must not be broken

1. **The PC is the authority.** The phone may create entries, fill a blank voucher number once, and edit
   (`edit`) or attach receipts to entries it created itself. It may edit or attach receipts to entries made
   elsewhere (`edit_register`) only while Windows Phone Access has "register editing" switched on for that
   phone (`edit_register_entries`); the PC checks ownership on every `push` and `blob` and answers
   `not_owner` otherwise. Edits carry the row `revision` and conflict if the PC copy changed. The phone never
   deletes anything the PC has. Do not widen these permissions without approval.
2. **`rows` and `local` stay separate.** A refresh replaces `rows` only. Nothing may delete or rewrite `local`
   except the user, a confirmed result from the PC, or retention of entries the PC copy already contains.
3. **Totals never double count.** "Not yet on the computer" = phone entries absent from `rows`
   (pending, failed, or synced-but-not-yet-pulled). Conflict and Not-on-computer entries are excluded from totals.
4. **Idempotency.** Entry ids and operation ids are created once on the phone and never regenerated on retry.
   `sent=1` is written before a push request; a sent-but-unanswered entry cannot be edited.
5. **Voucher numbers.** Never invent, renumber or auto-fill a number. Offer only numbers the PC reserved for this
   phone, or let the user type the number already on the paper bill, or save as "voucher number pending".
   No separate phone series (the owner rejected an M-series).
6. **Receipts.** Keep the exact bytes; hash on capture; never send a file whose hash no longer matches;
   mark Synced only when the PC returns the same SHA-256.
7. **After a PC restore** nothing is replayed automatically. Missing entries go to review (Send again / Remove).
8. **Updates** are installed only after signature, hash, package, version and certificate checks, and always
   through Android's own confirmation.
9. **Keys** stay outside the source tree. Do not generate replacement keys; the app can only be updated with
   the existing release keystore.
10. **Testing.** Do not start the Android emulator (the owner's PC cannot run it). Test logic on Windows with
    `test/run.mjs`; test plugins on the owner's real phone over USB when it is connected. Never claim a
    device test passed without running it. Use disposable data only.

## State at hand-off

See `C:\Users\abc\KharchaBook_Dev\HANDOFF.txt` (or the copy in the source ZIP root) for what is verified,
what is pending on a physical phone, and release blockers.

## Protocol summary (version 1)

`POST http://<pc>:<port>/api/sync`, header `X-KB: 1`, JSON `{v:1,d:<device id>,n:<nonce>,c:<ciphertext>}`.
Plaintext `{ctr,protocol,route,body}`; AAD `kbsync1|req|<device id>`; reply AAD `kbsync1|res|<device id>|<request nonce>`.
Routes: `hello`, `pull`, `push` (`create`, `edit`, `assign_voucher`; `edit_register` only on the direct
connection and only with register editing allowed), `blob`, `files_list`, `file_chunk`, `apk_manifest`,
`apk_chunk`, `insights_snapshot`, `sb_list`, `sb_entry`, `sb_preview`, `sb_add`. See `sync.py` `_route` for
the authoritative list.

## Planned for the next Android release

- **Keystore-wrapped sync key (audit #3).** The paired device key is currently stored in app preferences.
  Wrap it with an Android Keystore AES-GCM key (non-exportable, `setUserAuthenticationRequired(false)` so
  background-free manual sync still works), migrate the existing key on first launch of the new version, and
  keep the old value only until the wrapped copy decrypts successfully. Test the migration on the owner's real
  phone; a failed unwrap must lead to "Pair again", never to silent key regeneration.
Pairing: `{v:1,pair:1,n,c}` sealed with the one-time QR key, AAD `kbsync1|pair`.
Change the protocol only together with `sync.py` and raise `PROTOCOL` on both sides.

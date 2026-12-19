# KharchaBook Lite Android — AI collaboration contract

**First, every time (owner rule, 2026-12-02):** read `docs/WORK_LOCKS.md`. Claim your area with `python tools/checks/work_lock.py claim ...` before changing anything, never work in another agent's folder, and run `python tools/checks/check_all.py` (`--full` before a release) before any merge.

Start here. Then read `README.md` and, in the Windows source, `AGENTS.md`, `sync.py` (module docstring) and
`docs/QUALITY_TRACKER.md` (section "2.6.0 Android companion sync").

## FEATURE FREEZE (owner, 2026-11-24)
**No new features.** Only bug fixes, verified UI/UX fixes inside existing screens, tests and docs. Read the repository-root `docs/FEATURE_FREEZE.md` before any work: it lists what is allowed, who is fixing what, and which files are reserved.

## Rules that must not be broken

1. **The PC is the authority.** The phone may create entries, fill a blank voucher number once on an entry it
   created, and edit (`edit`) entries it created itself. It may edit entries made elsewhere (`edit_register`) only
   while Windows Phone Access has "register edits" allowed for that phone (`edit_register_entries`). Receipts may be
   added to any entry that exists on the computer since Windows 2.8.16 (owner decision): a receipt only adds a file
   and never changes the entry; allowing register edits does not by itself allow anything else. The PC checks
   ownership on every `push` (`sync.py` `_edit`, `_assign`): a refused edit or voucher fails. A receipt is checked
   per file in `_receive_blob` (the entry must exist and the bytes must match their SHA-256); a refused receipt is
   that file's conflict, not a failed sync. Edits carry
   the row `revision` and conflict if the PC copy changed. The phone never deletes anything the PC has.
   Do not widen these permissions without approval.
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

See `HANDOFF.txt` in the repository root (or the copy in the source ZIP root) for what is verified,
what is pending on a physical phone, and release blockers.

## Protocol summary (version 1)

`POST http://<pc>:<port>/api/sync`, header `X-KB: 1`, JSON `{v:1,d:<device id>,n:<nonce>,c:<ciphertext>}`.
Plaintext `{ctr,protocol,route,body}`; AAD `kbsync1|req|<device id>`; reply AAD `kbsync1|res|<device id>|<request nonce>`.
Routes: `hello`, `pull`, `push` (`create`, `edit`, `assign_voucher`; `edit_register` only on a direct `push`,
not through the relay, and only with register edits allowed), `blob`, `files_list`, `file_chunk`, `apk_manifest`,
`apk_chunk`, `insights_snapshot`, `sb_list`, `sb_entry`, `sb_preview`, `sb_add`, `ai_ask`, `ai_answer`, `ai_stop` (1.0.19 + Windows 2.8.4: Ask the guide; read-only, the computer's guide and AI answer, owner-approved 2026-12-04), `ai_ask` mode `auto` and `ai_rate` (1.0.20 + Windows 2.8.5: routine questions on the owner's AI server, and Right/Wrong saved on the computer, not in the books). See `sync.py` `_route` for
the authoritative list.
Pairing: `{v:1,pair:1,n,c}` sealed with the one-time QR key, AAD `kbsync1|pair`.
PIN pairing (1.0.18): `offer` (commit to phone key) -> `reveal` -> `confirm` (SHA-256 of the sealed finish request; Windows answers
`waiting` until approved, then `proof` = HMAC(PIN key, `kb-pin-v1|pc-confirm|<id>|<commit>`)) -> `finish`. The phone sends nothing sealed
with the PIN key before the proof checks out, and refuses a computer whose offer lacks `confirm:1`. Windows still accepts 1.0.17's finish without confirm.
Change the protocol only together with `sync.py` and raise `PROTOCOL` on both sides.

Tailscale (away from home, Windows 2.8.4, owner approval 2026-12-03, `docs/TAILSCALE_SYNC_DESIGN.md`): no Android change. A pairing code
may carry a 6th field `p[5]` = `<100.64/10 ip>:<port>`, which 1.0.18 stores as `manual_base` and tries first in `connect()`. Windows sends it
only while its sync-only Tailscale listener is running (the switch is off by default). That listener serves only `POST /api/sync`, refuses PIN
(`pin_lan_only`), and answers `503 tailscale_off` when the switch is off: that code must stay a plain error, never a `SyncStop`, so the phone
falls back to its Wi-Fi address. Do not add `tailscale_off` to the stop list in `_send`. PIN re-pairing clears `manual_base` (needs a new QR scan).
`test/tailscale_pairing.mjs` checks the Windows golden 6-field code, the oldest parser (`b81b649`) and the 503 fallback.

# Phone acceptance checklist — Add to Shared Bill (owner/device only)

This is the **physical-device-only** gate. It is not covered by the automated Edge screen test, and it is not marked VERIFIED here. Use a disposable Windows register only.

## Setup

1. On Windows, create a new disposable plot named `TEST SHARED BILL`.
2. Save three entries in it: `A` (Rs 15,000, voucher `SBA`), `B` (Rs 8,500, voucher `SBB`) and `Forgotten` (Rs 2,750, voucher `SBC`).
3. On Windows, group `A` and `B` into an existing Shared Bill with voucher `PHONE-SB` and attach a test receipt to the group.
4. Pair the phone with the same Windows computer and sync until `Synced to Windows` appears.

## Flow to accept

| Step | Expected |
| --- | --- |
| Open `Forgotten` on the phone | Detail sheet is read-only and shows **Add to Shared Bill**. |
| Tap **Add to Shared Bill** | Only `PHONE-SB` from `TEST SHARED BILL` is offered. No local bill is created. |
| Choose `PHONE-SB` | Preview shows 3 items and Rs 26,250, the original receipt stays linked, and no posting control appears. |
| Phone Back / system gesture on the picker and preview | The sheet closes or goes back without adding anything and without creating a duplicate. |
| Tap **Confirm** once | Toast says `Added to the shared bill on Windows.` The phone does not create a voucher or change a local amount. |
| Check the bill on Windows | 3 items, total Rs 26,250, original group receipt unchanged, 3 original register rows with unchanged vouchers and amounts. |
| Reopen the entry and try the action again | It reports that the entry is already in a shared bill; no second link is created. |
| Camera/receipt gesture on the new entry | Any receipt taken stays on that entry; it is not merged into the group receipt. |

Record `OK` or the exact observed text/screenshot for every row. Until this checklist is completed on the owner's paired phone, Android release acceptance stays `NO_GO`.

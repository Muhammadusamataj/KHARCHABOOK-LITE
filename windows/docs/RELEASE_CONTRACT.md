# Release contract — apply for every future authorized version

**Next approved combined release.** Use the five-file arrangement in [NEXT_RELEASE.md](NEXT_RELEASE.md). The Windows-only three-file delivery below describes the retained 2.6.1 baseline. Keep it in place until the combined release passes verification and the owner approves replacement.

See [release storage and cleanup](RELEASE_STORAGE.md) for disk checks, cold storage and cleanup approval.

## Owner's exact final artifacts (three only)
1. `KharchaBook-Lite-Setup-X.Y.Z.exe` — complete ready-to-install Windows installer.
2. `KharchaBook_Lite_vX.Y.Z_Source.zip` — complete source code for the exact version, **including the AI documentation handoff** and build/test files.
3. `KharchaBook_X.Y.Z_Signed_Update_Files.zip` — ready for extracting and using with the existing app's signed updater.

No separate HTML preview, screenshot ZIP, report document, extra installers, or demo exports unless explicitly requested. Give a concise changelog, tests run, known gaps and installation steps **in chat**. These rules are about final release deliverables; local development logs and automated tests are still necessary internally.

## Local-folder update (owner's usual method)
1. Make a verified backup of current records/attachments before updating.
2. Extract Signed Update ZIP. Locate the inner `KharchaBook Updates` folder containing the signed release manifest, signature and installers required by the manifest.
3. In KharchaBook: **Settings > Software Updates > Choose Folder**; select that extracted folder, then **Check for Updates > Install > Restart**.
4. Confirm the new version, records, V# references, receipt attachments, backup settings and running balances. Do not delete an earlier valid backup until real testing is complete.

An HTTPS update URL is also supported, but Google Drive publishing/cloud upload is **not mandatory** for personal local-folder updates. Do not change this workflow without a specific request.

## Packaging/signing safety
- Update manifests use Ed25519 and installer SHA-256. Verify **both**, and confirm manifest version/channel/sequence/schema compatibility. Never hand-edit the signed JSON.
- The private signing key is **not in this repository** and must stay private. Never embed it into source archives, source control, installers or Signed Update ZIP. If the key is unavailable, do not fake a signed release; report the blocker and give preparation instructions.
- Windows Authenticode code signing is different; it is not currently required for personal use. Do not promise the SmartScreen warning will disappear.
- Confirm that all three artifacts use the **same version** and that the signed ZIP's installer bytes/checksum match the standalone EXE.
- Never silently publish to stable/beta or overwrite a production update source without authorization. Maintain rollback and pre-update safety backup.

## Minimum release gate
- A verified change list with source references, data-format/migration status, and independent arithmetic checks for financial changes.
- Backend unit tests and relevant UI tests; desktop/mobile layout; accessibility checks for changed UI.
- If installer/update changes, run an actual signed-folder upgrade from the prior supported version under Wine and, when available, on physical Windows.
- Reconfirm: voucher numbers unchanged, full Excel original layout unchanged, filtered/period exports correct, receipts intact, backups merge/restore, no unintentional data write from selection/search/export.
- Report what was tested versus not tested; do not label a release "fully verified on Windows" based only on Wine.

See `packaging/release_tool.py` and `docs/UPDATE_PUBLISHING.md` for tool syntax, but **replace all old example versions with the actual approved version**.

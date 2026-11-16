# KharchaBook release guide

Start with [HANDOFF.txt](HANDOFF.txt), [PROGRESS.md](PROGRESS.md), [CHANGELOG.md](CHANGELOG.md) and [build instructions](BUILD_INSTRUCTIONS.txt). Use the existing private development branch `codex/android-source` for verified source changes. Commit the code and update the handoff, progress and changelog together. Preserve Git history.

- Private source: [KHARCHABOOK-LITE](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE/tree/codex/android-source)
- Public software downloads: [KHARCHABOOK-LITE-UPDATES](https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/releases)
- Saved update address in **both apps**: `https://github.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES`. Use the short repository address. Windows 2.6.7's address dialog truncates long URLs. Both updaters append `/releases/latest/download` and request their own asset names.

## Asset names

| File | Destination |
|---|---|
| `KharchaBook-Lite-Setup-<windows-version>.exe` | Windows release and local delivery |
| `kharchabook-updates.json` and `kharchabook-updates.json.sig` | Latest stable public release |
| `KharchaBook_<windows-version>_Signed_Update_Files.zip` | Local delivery. Public only if all nested installers pass privacy review |
| `KharchaBook-Lite-Android-<android-version>.apk` | Android release, latest stable public release for discovery, and local delivery |
| `kharchabook-android-updates.json` and `kharchabook-android-updates.json.sig` | Android release and latest stable public release |
| `KharchaBook_Android_<android-version>_Signed_Update_Files.zip` | Android release and local delivery, after nested privacy review |
| `KharchaBook_<windows-version>_Android_<android-version>_Combined_Source.zip` | Private/local delivery only |

## Release workflow

1. Confirm the owner's approved release scope. Check public tags, local archives and authorized issuance records before selecting the next versions, Android versionCode and independent signing sequences. The known baseline is Windows **2.6.13 / sequence 25** and Android **1.0.8 / code 108 / sequence 9**. Recheck on each release. Never reuse a sequence for different bytes.
2. Freeze the tested commit. Build changed platforms using the existing Windows NSIS/PyInstaller and Android Gradle workflows. Reuse exact verified files for unchanged platforms. Use the existing signing environment, Windows `windows/packaging/release_tool.py` and Android `android/tools/release_tool.py`. Extend the previous verified manifest with the correct tool. Keep private keys and credentials outside source, archives and GitHub. Verify trusted signatures, manifest sequences and payload SHA-256. Preserve Android package ID and signing certificate.
3. Run focused disposable verification for the changed feature and signed upgrade. Verify the database path, vouchers, amounts, timestamps, receipts, documents and backup as applicable. On Android check pairing and pending work during in-place upgrade if a disposable device is available. Label uncertified Android device upgrades clearly. Live installations require separate approval.
4. Inspect public artifacts and their nested contents. Historical Windows installers in the signed offline ZIP contain private examples. Keep those ZIPs local. Do not upload source, private receipts, backups, databases or credentials to the public repo. Third-party package versions and trusted public keys may appear in source.
5. Use tags `windows-v<windows-version>` and `android-v<android-version>`. Keep approved older tags and assets. Identify Android testing builds as prereleases. **Before a Windows release becomes Latest**, attach both platform manifests, both signatures, and the exact Windows EXE and Android APK named by the manifests. Carry forward the existing verified Android feed files on a Windows-only release. For Android-only releases, keep the Windows Latest tag and update its Android feed assets only when the owner approves offering that version through the shared feed. A standalone Android prerelease is skipped by GitHub Latest. Avoid publishing an incomplete Latest feed.
6. Verify from the actual saved URL using disposable clients. Check the public manifest and signature for each platform, selection from the previous version, and full download hash. Confirm a current version reports up to date. Report physical Android results separately. Verify manual asset URLs directly. Preserve manual offline signed ZIPs.
7. Archive the prior final release and verify its hashes before replacement. Put exactly the five deliverables (Setup, combined source, Windows ZIP, Android APK, Android ZIP) in `J:\KharchaBook_Final`. Retain prior artifacts if verification fails. Record release links, versions, sequences, hashes, verification and pending items in the private handoff and progress files. Live installation remains a separate action.

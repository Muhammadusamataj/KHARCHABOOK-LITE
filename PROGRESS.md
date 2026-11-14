# KharchaBook Lite — Progress

Last reviewed from owner-shared reports: 2026-11-14. **This is an informational checkpoint, not independent certification of the installed software.**

## Installed versions (last documented)

- Windows: **2.6.4**, signed update sequence **15**.
- Android: **1.0.6**, versionCode **106**, signed update sequence **7**.
- Owner-confirmed working: Android QR pairing, Android expense editing, Windows exact amount search and ordinary direct Wi-Fi sync.

## Development/source evidence

- KB-01 through KB-21: **21/21 reported verified at development-source level**, with newer features not yet delivered in installed Windows 2.6.4.
- KB-22: quantity-based rate per 1, 10, 100, 1,000 or custom basis, reported implemented in Windows **2.6.6** and Android **1.0.7/code 107** development source.
- Latest owner-shared candidate report: **unsigned** Windows 2.6.6 and Android 1.0.7 candidates passed limited disposable checks. Signing and GitHub publishing were authorized for a subsequent Codex task, but no completion evidence for those steps has yet been shared here.
- Signed private Windows **2.6.5/sequence 16** was reported verified on a disposable Settings upgrade. Sequence 16 must not be reused.

## Outstanding verification and delivery

- Confirm latest exact Windows and Android local source trees are committed and pushed **after privacy/history review**. Do not infer completeness of this repo from this document.
- Verify selected release version, signing sequences, and exact signed Windows 2.6.6/Android 1.0.7 artifacts before release claims.
- Verify disposable in-place signed upgrades, KB-22 sync compatibility and file hashes for the exact candidates.
- **Public updates repo:** not yet created or verified. See [Release channels](docs/RELEASE_CHANNELS.md).
- GitHub-hosted update discovery and download: pending independent end-to-end verification.
- Real-device upgrades require separate owner authorization. Proxmox relay remains deferred.

## Definitions

- **Source verified** ≠ packaged.
- **Packaged** ≠ signed.
- **Signed** ≠ published.
- **Published** ≠ installed.
- **Installed** ≠ owner-confirmed working.

Use exact GitHub commit/release links and signed manifests when updating this progress file. Never include private vouchers, financial data, receipts, signing keys or credentials.

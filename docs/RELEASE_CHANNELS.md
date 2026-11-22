# KharchaBook Lite — GitHub Source & Update Channels

**Status:** Architecture documented; public distribution repository and hosted feeds NOT YET CREATED or verified.

## Why two repositories?

1. **PRIVATE source:** `Muhammadusamataj/KHARCHABOOK-LITE` (existing). Keep complete, sanitized Windows and Android source, assets, build instructions, tests, `PROGRESS.md`, release documentation and reviewable commits here. GitHub connection can read this only when authorized. Do not change visibility.
2. **PUBLIC download-only repository:** proposed `Muhammadusamataj/KHARCHABOOK-LITE-UPDATES` (not yet created). Publish *only* approved, signed Windows/Android installers, signed update ZIPs, signed update-feed metadata and release notes; no application source or confidential information. Anyone may fetch signed updates without a private GitHub token.

A GitHub Release in a private repository is not a public download channel. Source and binary distribution must remain separate.

## Proposed public update feeds (NOT LIVE until verified)

- Windows: `https://raw.githubusercontent.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/main/kharchabook-updates.json`
- Android: `https://raw.githubusercontent.com/Muhammadusamataj/KHARCHABOOK-LITE-UPDATES/main/kharchabook-android-updates.json`

The actual applications must use the exact feed schema and trusted signing keys already supported by their updaters. Verify these paths, signed manifest authenticity, URLs, HTTPS download, asset hashes, version and monotonic sequence checks from disposable clients; do not weaken validation or embed a private GitHub token.

## Release workflow

1. Save each completed, tested logical source change as a reviewable commit in the private repo. Update `PROGRESS.md` and `CHANGELOG.md`. Do not auto-push broken code to stable.
2. Before any sync, check both current files **and Git history** for signing keys, credentials, sensitive screenshots, real receipts, SQLite data, backups, or other confidential data. Use fictional examples.
3. Freeze and hash the exact reviewed candidate; reconcile versions and unused signing sequences before signing.
4. Sign once using authorized keys kept on the owner's machine; test actual signed upgrade on disposable populated Windows/Android data and check financial/attachment preservation.
5. Only publish **approved** exact signed binaries and their signed update metadata to the public download-only repo's GitHub Releases and feed. Never reissue a signing sequence for different bytes.
6. Update `PROGRESS.md` separately for SOURCE VERIFIED, PACKAGED, SIGNED, PUBLISHED, INSTALLED and OWNER-CONFIRMED; none implies the next.
7. Keep a local private five-file archive/delivery set at `J:\KharchaBook_Final` when approved, with combined Windows+Android source ZIP **local/private only**. Do not publish that source ZIP in the public updates repo: doing so would defeat the private-source design.

## Safety / boundaries

- Do not publish private source, financial databases, voucher/receipt photos, phone data, backups, signing keys or tokens to the public repo.
- Never convert the existing source repository to public.
- No silent live Windows or vivo installation; obtain user approval.
- Do not resume Proxmox relay development merely to set up GitHub-hosted updates.
- If GitHub-hosted automatic updates are not yet implemented or tested end-to-end, report that honestly; manual signed ZIP remains the fallback.
- Coordinate creation of the public repository with the owner and do not repurpose another project's public repository.

## Current implementation boundary

These are setup instructions, **not evidence that an update server, hosted release, current source push, or signed release has been completed**. Codex on the owner's Windows PC must use the local source, signing environment, and verified release records to complete the channel safely.

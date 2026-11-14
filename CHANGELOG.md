# Changelog

## Unreleased — Android Home usability

- Add a read-only **Recently added** list to Home. It shows up to five entries with known creation timestamps, identifies each register, and opens the existing entry detail. Older entries without a reliable creation time remain accessible in their register and are not assigned invented timestamps.
- Focused synthetic browser acceptance passed 15/15 after excluding two unrelated PIN-confirmation cases because the disposable Windows test endpoint returned no QR payload for those cases. Native Android behavior remains unverified.

## Windows 2.6.7 stable and Android 1.0.8 testing prerelease

- Allow explicitly authorized paired phones to queue and edit confirmed Windows register entries through direct encrypted sync.

## Windows 2.6.6 and Android 1.0.7

- Add optional rate basis per 1, 10, 100, 1,000 or a custom quantity, and require confirmation for unusually large totals.
- Preserve rate basis across supported sync, Windows Excel round-trips and backup restore.
- For earlier Windows changes, see [Windows changelog](windows/CHANGELOG.md).

Windows startup fix (development): Start with Windows now recognizes Setup-registered custom install paths. Four focused checks passed. Packaged upgrade and Windows sign-in verification pending.

Windows 2.6.8 (signed sequence 19): custom install startup verified in Windows Sandbox. Signed 2.6.7 upgrade preserved the disposable database and attachment hashes. Enabled Start with Windows from General and verified tray launch with --tray. Android remains 1.0.8.

## Quiet Precision (in development)

- Refine desktop and Android styling while retaining existing controls and handlers.
- Android register: group the existing sort and entry-creation-date selectors in a compact, phone-width toolbar; rebuild the local web bundle from source. Browser screen checks passed 16/16 on synthetic data; no APK was built and native phone verification remains pending. See the before/after captures linked from `PROGRESS.md`.

- Record additional packaged report, backup/restore and responsive layout acceptance, and consolidate the parity matrix.

- Quiet Precision draft: 14 additional risk-based workflows passed. [Evidence and remaining gates](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md).

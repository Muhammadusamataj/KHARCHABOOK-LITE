## Android 1.0.9 testing

- Quiet Precision Android layout, Photo first, exact amount search, amount sorting and improved Wi-Fi rediscovery.
- Signed build 109, sequence 10. Manual prerelease. Owner in-place verification pending.

# Changelog

## Unreleased — Android Quiet Precision

- Refine Home, Registers, Add/Edit Expense, Entry Detail and Settings with the same layout and colors. Keep Photo first, Supporting Documents, receipt, pairing and signed update actions.
- Put description and amount first with a pinned Save and Cancel bar. From Home or Settings, choose the target register before adding when multiple registers exist.
- Show the five most recently created entries on Home, opening each entry in its original register context. Keep amount sorting, creation-date filters and exact register search in the same interface.
- Keep late Photo first results out of reopened registers after leaving the original capture screen.
- Avoid blocking Wi-Fi rediscovery on repeated disk writes while keeping request counters durable across restart.

## Unreleased — Android register search

- Match numeric queries against the exact amount, including formatted rupee amounts within combined searches. Support expense date searches and exact voucher searches such as `voucher:V90`.
- Keep delayed search refreshes inside the active register so Back during typing no longer causes a focus error.

## Unreleased — Android register usability

- Add amount-highest-first sorting to Android registers. Sorting composes with search and entry-creation-date filters and does not change financial totals.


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
- Android register: group the existing sort and entry-creation-date selectors in a compact, phone-width toolbar; local web bundle built from source, no APK built; focused browser screen suite passed 16/16 on synthetic data, with native phone verification pending. See the before/after captures linked from `PROGRESS.md`.

- Record additional packaged report, backup/restore and responsive layout acceptance, and consolidate the parity matrix.

- Quiet Precision draft: 14 additional risk-based workflows passed. [Evidence and remaining gates](windows/docs/QUIET_PRECISION_RISK_ACCEPTANCE.md).

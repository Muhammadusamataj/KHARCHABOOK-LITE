# KharchaBook development progress

| Platform | Source | Packaged and signed | Verification | Published and installed |
|---|---|---|---|---|
| Windows | 2.6.6, KB-01–KB-22 | Setup and signed update sequence 17 | Disposable Settings upgrade from 2.6.4 passed. Database path, vouchers, timestamps, balances, receipts, supporting documents and verified backups survived. | GitHub publication pending. Live baseline reported as 2.6.4. |
| Android | 1.0.7, code 107, KB-22 rate basis | Release APK and signed update sequence 8 | APK certificate matches 1.0.6. Built-in update verification and tampered-manifest rejection passed. Disposable source-level migration and sync passed. | GitHub publication and signed APK in-place upgrade pending. Live baseline reported as 1.0.6. |

The owner previously confirmed Windows amount search, Android QR pairing and Android entry editing on the existing installations. Those confirmations do not establish installation or device verification of these candidates.

- [KB-01–KB-21 audit](windows/docs/KB01_KB21_AUDIT_2026-11-13.md)
- [KB-22 behavior and focused test commands](windows/docs/KB22_DEVELOPMENT.md)
- [Current resume instructions](HANDOFF.txt)

GitHub is private. Authenticated manual downloads can be supported after publication. The existing Android updater reads an update ZIP or checks the paired computer. The Windows HTTPS updater requires a reachable signed manifest. A credential-free hosted feed for both applications remains outstanding.

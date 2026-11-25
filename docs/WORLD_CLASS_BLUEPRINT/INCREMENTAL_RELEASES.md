# Incremental signed release + owner testing train
**Owner preference:** Ship safe approved increments as real updates through existing application mechanisms, so owner can test gradually instead of a huge final release. This is not permission to bypass mandatory signing, production backup, or OS installer consent.

## Cadence
1. P01 completed approved finance fix → small Windows signed patch, only after regression + Sandbox + public verifier + actual authorization.
2. P02 audit/ P03 prototype = NO product version bump (docs and design only).
3. P04 approved UX slices → ship separately per platform (small Windows patch or Android patch), rather than holding every UX change until full redesign.
4. P05 QA, owner field feedback and independent accountant issues → follow-up patch cycles if confirmed, keeping every release reversible.
5. If previous candidate not owner-tested, may continue safe isolated dev, but **do not claim user acceptance** or automatically pile up risky installs.

## Windows candidate (EVERY release)
- Fetch current latest signed public version, next sequence must be live+1. Do not hardcode 2.7.12/39 if feed changed.
- Verify correct version in `windows/app.py`, NSIS and version info and SHA.
- Full Python + sync + relevant/focused Edge regression on J: synthetic homes.
- Build Windows installer; fresh previous→new Windows Sandbox upgrade with synthetic populated book, backup check, original IDs/vouchers, byte hashes, rollback and unchanged balances.
- Confirm applicable standing publish approval and all gates PASS. If any mandatory failure, stop signing/publication.
- Sign through existing release tool **using only key path**, never print/read/upload key contents; publish GitHub public updates; `verify_public_release.py` PASS.
- In installed app owner uses existing Settings → Software Updates / verified feed → Check → Install/Restart with OS consent; no forced background install. Record before/after owner feedback after authorized use.

## Android candidate (EVERY release)
- Confirm package ID, existing production signing certificate/keystore location (never print/copy), versionCode strictly increases, signed feed seq live+1.
- Run `android/test/run.mjs`, `android/test/screens.mjs`, update signature tests, compatible Windows sync protocol tests, syntax/bundle, signed ZIP/manifest/hash checks.
- Test upgrade on isolated environment; preserve paired state, local pending entries, original IDs/vouchers/SHA. Native device test only with owner's permission.
- Publish official signed APK and update ZIP via existing shared GitHub releases without breaking or replacing Windows platform assets.
- Owner uses Android app's **Check GitHub** / **Choose update file** (if needed) → Android PackageInstaller confirmation. No ADB forced install, uninstall, data clear or silent re-pair.

## Shared public GitHub feed rules
Always preserve unchanged Windows or Android files byte-for-byte when promoting other platform's release; verify both manifests/hashes, old-client update selection and current-version no-update. Clearly label RELEASED, DOWNLOADED, INSTALLED, DEVICE_VERIFIED and OWNER_CONFIRMED separately.

## Owner feedback cycle
After each actually installed safe update, present a short Roman Urdu checklist: ordinary Date/Description/Amount entry, voucher original search, receipt open, sync, relevant new feature; user reports errors/screenshots. OpenCode reproduces on synthetic fixtures, creates smallest fix PR, runs gates and releases a signed patch if needed. Never fix financial data directly from user feedback without review and approval.

## Red release conditions
Any data fingerprint mismatch, changed voucher/original date, missing/corrupt receipt SHA, double journal, unexplained balance, auth/signature failure, broken rollback/backup, unresolved critical regression, or absent permission => NO PUBLISH, NO INSTALL. Document exact blocker and next safe step.

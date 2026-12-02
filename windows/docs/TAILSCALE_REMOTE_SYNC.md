# Tailscale remote phone sync (opt-in)

Owner-approved override of the earlier "Tailscale excluded" note. Local Wi-Fi sync stays unchanged.

## What changed

- **PC:** new standalone `tailscale_phone.py` (plus `START_TAILSCALE_PHONE.bat`). It opens a second HTTP listener bound only to the PC's Tailscale IPv4 and reuses the existing `app.Handler`. Nothing else in `app.py` is modified; the sealed sync protocol, pairing, passcode, permissions, voucher rules and receipts are unchanged.
- **Phone:** one pairing stores **both** addresses — the local Wi-Fi address and the Tailscale address. Sync tries Tailscale first, then LAN, then the saved LAN subnet (never the tailnet subnet). Once paired, it works in both places without re-pairing. A manual Tailscale address field remains as a fallback for phones paired before this change.
- **Relay:** the existing HTTPS relay path is now reachable from the phone UI (`RELAY_RELEASE_ENABLED = true`). It is still opt-in: without a configured `relay_config` nothing is sent to a relay. A relay needs an external HTTPS service plus a Windows relay worker; none is deployed, so Tailscale direct sync is the working remote route.

## Setup

1. On the PC: Tailscale signed in; on the phone: Tailscale signed in to the same tailnet.
2. In KharchaBook Windows: Settings › Phone Access: enable phone access and keep the phone paired.
3. Run `START_TAILSCALE_PHONE.bat` (or `python tailscale_phone.py`) from the Windows source folder. It prints `TAILSCALE_BASE=http://100.x.y.z:8765`.
4. Run `python tailscale_phone.py --pair` once. It writes `tailscale-pair.svg` and prints a pairing code carrying **both** the local address and the Tailscale address. Scan that one QR in Settings › Computer. From then on the phone syncs at home over Wi‑Fi and away from home over Tailscale — no second scan, no manual address.
5. To go back to local-only use, tap **Clear** on the phone and close the PC listener. If the PC's Tailscale IP changes, run `--pair` once more and scan the new QR.

## Gates and limits

- Host gate still applies: only the Tailscale IP is accepted on that listener (`windows/tests/test_tailscale_listener.py`).
- No public listener, no cloud account, no new keys, no protocol bump, no background sync.
- The phone can only do what it could on Wi-Fi: create/receipts, permitted edits; the PC stays authoritative.
- No physical-phone or live-tailnet test has been run here. Tests used disposable data and a loopback alias.

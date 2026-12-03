# Tailscale away-from-home sync: final design (Windows 2.8.4, no Android change required)

Status: design only. I checked it against main f07304e (Windows 2.8.3 / Android 1.0.18) in J:\kb-windows-combined\control. I edited nothing and ran nothing against real data.

## 1. Overview

The owner wants the phone to sync with the PC when it is away from home Wi-Fi, over the owner's own tailnet. Android 1.0.18 already supports this: pairing-code field p[5] becomes `meta.manual_base`, and the phone tries that address before the LAN address (android/src/core/sync.js:41, 146-160, 233-247). Windows never sends p[5] today (windows/app.py:1469), and nothing listens on the tailnet address.

This design adds three things, all inside the running app.py process:
1. An owner switch, **"Sync away from home (Tailscale)"**. It is off by default and only works while Phone Access is on.
2. A third HTTP listener that is **sync-only**. It is bound to the PC's confirmed Tailscale IPv4 address on the same port as the other listeners.
3. A 6th pairing-code field `p[5] = <tailnet-ip>:<port>`, added only while that listener is actually running.

There is no second process, no `setup()` call, no new cloud service, no firewall change, no admin rights, and no change to sync.py, lan.py or phone_access.py.

### Why PR #128 failed, and how this design differs
| PR #128 failure | Cause | This design |
|---|---|---|
| Pairing never completed | `pair_start()` ran in a throwaway process (sync.py:197-200, 288-289) | The pair code is built in the running app's `SYNC`, in `/api/lan/sync/pair` (app.py:1467-1469) |
| `.work` wiped | A second process called `app.setup()` (app.py:177-181) | No new process and no `setup()`. A sentinel test proves this |
| Phone Access ignored | `lan.enabled` was read only at launch | The listener is started and stopped by start_lan/stop_lan, and settings are re-checked on every request |
| Second listener process | A separate interpreter with its own locks | A thread in the same process that shares SYNC, GUARD, `_slock` and MUTATION_LOCK |
| Test never ran | pytest-style functions under `python -m unittest` (tools/checks/check_all.py:106-112) | `unittest.TestCase` classes, registered in suites.json, and a run of 0 tests counts as a failure |

## 2. How it works

```
Phone (Tailscale app on) --http://100.x.y.z:PORT/api/sync (sealed)--> TS listener (thread 'tailnet', sync_only)
Phone at home            --http://192.168.x.y:PORT/api/sync (sealed)--> LAN listener (unchanged)
Desktop UI               --http://127.0.0.1:PORT--> loopback (unchanged)
                 all three are ThreadingHTTPServer objects inside one app.py process, sharing SYNC/GUARD/locks
```
Android connect() tries manual_base (Tailscale) first with a 5 s timeout, then base (LAN), then discovery and the subnet scan (sync.js:243-279). Every request is still an AES-256-GCM sealed envelope with a strictly increasing counter (sync.py:308-342).

## 3. Windows changes (windows/app.py, windows/static/features.js, tests)

### 3.1 Setting and switch
- New key `settings['lan']['tailscale']` (bool). A missing key means false. It is written through the existing atomic settings writer (app.py:148-158).
- `POST /api/lan/tailscale/enable` requires `lan.enabled`. Otherwise it fails with "Turn on Phone Access first." It saves true, calls `start_tailnet()`, and returns lan_state.
- `POST /api/lan/tailscale/disable` saves false, calls `stop_tailnet()`, and returns lan_state. It does not revoke devices; phones keep syncing on Wi-Fi.
- Both routes sit under `/api/lan`, so they are computer-only through LOCAL_ONLY_PREFIX (phone_access.py:5, app.py:448-449), and they need X-KB:1 (app.py:438-439). REMOTE_ROUTES and tests/test_phone_routes.py do not change.

### 3.2 Detecting the tailnet IP: `tailnet_ip() -> (ip|None, reason)`
1. stdlib: UDP socket, `connect(('100.100.100.100',53))`, then `getsockname()[0]`. This sends no packet.
2. It must be inside `ipaddress.ip_network('100.64.0.0/10')`. Reuse PR #128's regex or use the ipaddress module.
3. It must equal the first line of `tailscale.exe ip -4`. Find the exe with `shutil.which('tailscale')`, then `%ProgramFiles%\Tailscale\tailscale.exe`. Run it with `timeout=5` and `creationflags=0x08000000` (CREATE_NO_WINDOW, already used at app.py:1972, 2331). This step stops the app from binding an ISP CGNAT 100.x address on the Wi-Fi adapter. Tailscale's Windows installer always installs tailscale.exe, so this adds no new dependency.
4. Reasons returned: `not_installed` (exe not found), `not_connected` (no 100.64/10 address, CLI error or timeout), `mismatch` (stdlib and CLI disagree), `ok`.
- It runs only on enable, at startup and on the network_watch tick, never per request. The shipped app has **no environment override**. Tests monkeypatch the function.

### 3.3 Listener lifecycle (new globals next to LAN_SERVER)
- `TS_SERVER = {srv, ip, port, error, reason}`.
- `start_tailnet()`: first `stop_tailnet()`. If `not (lan.enabled and lan.tailscale)`, return. Then call `tailnet_ip()`; if there is no IP, set error/reason and return. If `ip == LAN_SERVER.get('ip')` (exit-node collision), set an error and return; see 3.7. Otherwise bind `ThreadingHTTPServer((ip, MAIN['port']), Handler)` with `remote=True`, `lan_ip=ip`, `sync_only=True` and `daemon_threads=True`, run it in a daemon thread named `'tailnet'`, and log it. If bind raises OSError (for example WinError 10049 before Tailscale signs in), record the error. It never binds 0.0.0.0 and never moves to another port, because the port is part of the pairing code.
- `stop_tailnet()`: shutdown plus server_close, then `srv=None`. It does **not** call `SYNC.pair_cancel()`, so rebinding the tailnet listener never cancels a QR on screen.
- Wiring:
  - **start_lan()** (app.py:2231-2249): restructure the two early returns (no IP at 2233-2235; bind error at 2248-2249) so `start_tailnet()` runs on every exit path. Tailscale can then serve even when the LAN bind failed.
  - **stop_lan()** (app.py:2250-2258) calls `stop_tailnet()` first. `/api/lan/disable` (app.py:1460-1462) therefore closes both listeners.
  - Startup (app.py:2473) is already covered because it goes through start_lan().
- **network_watch** (app.py:2416-2425) gains an independent tailnet branch on the same 60 s tick. If the switch is on: re-detect; if the IP differs from `TS_SERVER['ip']`, call `start_tailnet()` only, never start_lan(); if the listener is down, retry. If the switch is off, do nothing.
- Address memory: save `settings['lan']['tailscale_ip']` each time a bind succeeds. If a new bind uses a different IP from the saved one, set `lan.tailscale_ip_changed_at`. The UI then shows the "address changed" message (section 8) until the next QR pairing completes, which clears the flag.

### 3.4 Sync-only gate in `Handler.gate` (app.py:431-450)
Insert this right after the Host/X-KB/Origin checks and before the `if self.remote:` session block:
```python
if getattr(self.server,'sync_only',False) and not (self.command=='POST' and path=='/api/sync'):
    self.send(404,''); return False
```
- `/`, `/login`, `/api/login`, `/health`, `/static/*`, `/__quit` and every phone-browser route are unreachable over the tailnet. The passcode login is never exposed tailnet-wide.
- The Host check (app.py:432-436) admits only the literal tailnet IP, because `lan_ip=ip`. MagicDNS names are deliberately not accepted, which keeps DNS-rebinding protection.

### 3.5 `/api/sync` branch (app.py:1091-1093)
```python
if p=='/api/sync':
  lan=load_settings().get('lan') or {}
  if not lan.get('enabled'): return self.error('disabled',403)          # unchanged
  so=getattr(self.server,'sync_only',False)
  if so and not lan.get('tailscale'): return self.error('tailscale_off',503)   # NOT 'disabled'
  d=self.body(3_000_000)
  if so and 'pin' in d: return self.error('pin_lan_only',403)
  code,out=SYNC.handle(d,self.client_address[0]); return self.send(code,out)
```
- Why the code is `tailscale_off` with 503: sync.js:225 turns `revoked|unknown_device|disabled` into a SyncStop, and connect() rethrows SyncStop (sync.js:244-245), which would block the LAN fallback. Any other non-200 reply becomes a plain Error, so the phone falls through to its LAN address.
- PIN (H1) stays LAN-only. The refusal happens in app.py before any PIN state is touched, so **sync.py stays byte-identical**. QR `pair` envelopes are allowed, because their 32-byte key exists only on the PC screen.
- Phone Access off still returns `disabled`, as it does today. On the phone that correctly reads "Phone access is turned off on the computer." (sync.js:21).

### 3.6 Pairing code (app.py:1467-1469)
- The precondition stays `LAN_SERVER['srv']`. Pairing happens at home once.
- Build the same 5 fields as today. If `TS_SERVER['srv']` is running, append `f"{TS_SERVER['ip']}:{TS_SERVER['port']}"`.
- Never append an empty value, a guessed address, a non-tailnet value or a MagicDNS name. An invalid p[5] makes the whole 1.0.18 pairing fail (sync.js:41).
- `lan_state` (app.py:1056-1067) reports whether the current code carries away-from-home sync, so the dialog can say so.

### 3.7 Exit-node guard in start_lan()
If `local_ip()` (app.py:215-220) returns an address inside 100.64/10 that `tailnet_ip()` confirms, a Tailscale exit node owns the default route. In that case use the first RFC1918 IPv4 from `socket.getaddrinfo(socket.gethostname(), None, AF_INET)`. If there is none, show "Phone access found only the Tailscale network; connect to Wi-Fi." The full phone-browser surface is then never bound to a tailnet address by accident, which can happen today, and p[2] stays a real LAN address. This changes nothing unless an exit node is in use.

### 3.8 Status and UI
- `lan_state` gains `tailscale: {enabled, running, ip, port, reason, error, ip_changed}`. For each sync device it adds `last_route: 'tailscale' if device['ip'] is in 100.64/10 else 'wifi'`. The device `ip` is already saved on every sync (sync.py:321-326), so nothing new is stored and sync.py is not touched.
- features.js Phone Access card: the switch, a one-line status (section 8), and a note: "Use Scan pairing code, not PIN, to set up away-from-home sync. Phones paired before turning this on need one new scan."
- PIN dialog line while the switch is on: "PIN pairing works on the same Wi-Fi only and turns off away-from-home sync on that phone."
- Tray tooltip (app.py:2313): "Phone access listening on this PC + Tailscale" when TS_SERVER is running.

## 4. Android changes
- **Phase 1: none.** 1.0.18 parses p[5] (sync.js:41, 45-57), tries LAN and then the tail address during pairing, 8 s each, well inside the 600 s offer (sync.js:146-149; sync.py:33). It stores manual_base (sync.js:157), tries manual_base first in connect() (sync.js:243), never subnet-scans 100.x (sync.js:267-279), and allows cleartext to any host (AndroidManifest.xml:11).
- **Optional 1.0.19, UX only, no protocol change:**
  - an "unreachable" text that mentions Tailscale when manual_base is set (sync.js:19);
  - a read-only "Away from home: on/off" line taken from `state().manual_base` (sync.js:69, main.js:906-908);
  - a warning before PIN re-pairing a phone that has manual_base (sync.js:122, 157).
- Not included: an editable address field, VPN-network discovery (KbPairingPlugin stays Wi-Fi-only), and pushing the address through the sealed `hello`.

## 5. Pairing format
```
kbpair1|<server_id>|<LAN ip>:<port>|<b64 32-byte key>|<hostname<=40>[|<100.64/10 ip>:<port>]
```
- With the switch off, the code is byte-for-byte the 2.8.3 format.
- p[5] is a numeric IPv4:port with no scheme; Android adds `http://`.
- The QR is still one segno code at error level 'm'; the extra field is about 20 characters.

## 6. Phone Access and security
- **Threat model.** Every node on the tailnet can reach tail_ip:port: the owner's other devices, shared-in nodes, or a compromised node. Personal tailnet ACLs allow everything by default.
- **What they can reach.** Only POST /api/sync; everything else returns 404. Without secrets a peer gets 401 unknown_device, a failed unseal, or the per-IP growing lockout up to 600 s (sync.py:308-342). Pairing needs the one-time 32-byte QR key: 600 s, 5 failures and the offer closes, one use only, held in memory (sync.py:197-200, 286-306). PIN is refused on the tailnet listener, so a tailnet peer cannot race a PIN the owner is approving at home. A replayed request gets 409 (the L9 counter, sync.py:321-326).
- **Deny-by-default.** The listener needs lan.enabled AND lan.tailscale, both when it binds and on every request. The switch routes are computer-only. The default is off. REMOTE_ROUTES does not change.
- **Off means off.** Turning the switch off closes the socket, and new codes drop p[5]. Turning Phone Access off closes both listeners, cancels pairing, and makes every listener return 403 `disabled` (app.py:1092). A revoked device is rejected on every listener at once, because there is one SYNC object (sync.py:185-195).
- **One process.** No settings lost-updates, no counter races, no `.work` wipe.
- **Transport.** Plain HTTP inside Tailscale's WireGuard tunnel, and the payload is also sealed end to end. No cookies cross the tailnet listener.
- **Firewall.** Tailscale's own `Tailscale-In` rule allows inbound traffic to the tailnet IP on Private/Domain, and Tailscale forces its adapter to Private (verified from source and on this PC). The app makes no firewall calls and needs no admin rights.
- **Residual risks.** A peer can learn that the endpoint exists. Each tailnet IP gets its own lockout budget, but brute-forcing a 256-bit key is infeasible. Optional hardening is a Tailscale ACL that limits the port to the phone; it is owner's choice and not required.

## 7. Compatibility
| Case | Result |
|---|---|
| New PC, switch off | 5-field code, same as 2.8.3, no new bind |
| New PC, switch on, Android older than 1.0.18 | Every parsePairing since b81b649 needs only length>=4 and reads p[0..4], so p[5] is ignored and the phone pairs over LAN (verified at the oldest snapshot; 1.0.9-1.0.17 assumed the same) |
| New PC, switch on, Android 1.0.18 | Away-from-home sync works after one QR scan; phones paired earlier keep LAN sync |
| Old PC 2.8.3 with 1.0.18 | tail='' and manual_base cleared, as today |
| Tailscale down or switch off on a phone that has manual_base | Up to 5 s spent on manual_base, then LAN (sync.js:243-245); the 503 race also falls back |
| Downgrade to 2.8.3 | Unknown `lan.tailscale*` keys are ignored and no tailnet listener starts |

## 8. Failure and status messages (Windows, one sentence plus an action each)
- Off: "Off: phones sync only on the same Wi-Fi."
- Phone Access off: "Turn on Phone Access first."
- not_installed: "Tailscale isn't installed on this computer. Install it from tailscale.com, sign in, then turn this on again."
- not_connected: "Tailscale isn't connected on this computer. Open Tailscale and sign in; KharchaBook will retry every minute."
- mismatch: "KharchaBook couldn't confirm the Tailscale address. Restart Tailscale; KharchaBook will retry every minute."
- exit node: "Tailscale is using an exit node; away-from-home sync is paused. Turn off the exit node on this computer."
- bind error: "Away-from-home sync couldn't start (<reason>). KharchaBook will retry every minute."
- ready: "Ready at 100.x.y.z:PORT. On each phone, scan a new pairing code once."
- ip changed: "Your Tailscale address changed. Scan a new pairing code on each phone to sync away from home; Wi-Fi sync still works."
- device line: "Last sync: over Tailscale" or "Last sync: on Wi-Fi".
- help tip: "Away from home the phone needs the Tailscale app connected, and this computer must be on, awake and running KharchaBook. If it still fails, open Windows Security > Firewall > Allow an app and allow KharchaBook on Private networks."

Phone-side messages are unchanged in phase 1, and the Wi-Fi-only "unreachable" text stays (sync.js:19).

## 9. Test plan
All tests are new, in **windows/tests/test_tailscale_sync.py**. They are `unittest.TestCase` classes registered in tools/checks/suites.json. check_all.py must treat a "Ran 0 tests" result (exit 5) as a failure.
- **Isolation.** Set `KHARCHABOOK_HOME` (app.py:22) to a fresh temp folder and `KHARCHABOOK_PORT` to a free port before importing app. Reuse the patterns in windows/tests/test_sync.py. A guard asserts that ROOT is under the temp folder. No second process, no real data, no phones.
- **Fake tailnet.** Monkeypatch `tailnet_ip` to return `('127.0.0.2','ok')`; Windows binds the 127/8 range.
- **Detector unit tests.** Accept 100.64.0.1 and 100.127.255.254. Reject 100.63.255.255, 100.128.0.1, 10.0.0.5 and ''. CLI missing gives not_installed. CLI timeout or garbage gives not_connected. CLI disagreeing with stdlib gives mismatch. A CGNAT 100.x with no CLI confirmation gives no listener.
- **Lifecycle.** Nothing binds when lan.enabled is false, when lan.tailscale is false, or when there is no IP. The listener binds when both settings are on. `/api/lan/tailscale/disable` gives refused connections while the LAN listener still serves. `/api/lan/disable` closes both. A tailnet-only rebind through network_watch does not cancel a pending `SYNC.pairing`. start_lan's early-return paths still call start_tailnet.
- **Gate.** On the tailnet listener, GET /, GET /login, POST /api/login, GET /health, GET /static/app.js and GET /api/sync all return 404. A wrong Host (127.0.0.1 or x.ts.net) returns 403. A missing X-KB returns 403. A good request reaches SYNC.handle.
- **Sync route.** With lan.tailscale=false but the socket still up, the reply is 503 `tailscale_off`, not `disabled`. A body containing `pin` returns 403 and `SYNC.pairing` is unchanged. With lan.enabled=false the reply is 403 `disabled`.
- **End-to-end pairing in-process.** Call `/api/lan/sync/pair` on loopback and assert 6 fields with p[5] == `127.0.0.2:PORT`. Then use the sealed client helpers from test_sync.py against the tailnet listener: pair (AAD `kbsync1|pair`), hello, pull. A counter already used on the LAN listener is rejected with 409 on the tailnet listener (one shared SYNC). After `SYNC.revoke(did)` the reply is 403.
- **Pair-code format.** With the switch off, exactly 5 fields matching the 2.8.3 regex. With it on, field 6 matches `^100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d+\.\d+:\d+$`; use a patched real-range IP for the format test only.
- **Exit-node guard.** local_ip patched to equal the tailnet IP: the LAN listener binds the RFC1918 fallback or reports the Wi-Fi error, and the tailnet listener does not collide.
- **Safety.** A sentinel file in `.work` survives enable, disable, rebind and pair cycles.
- **Regression.** tests/test_phone_routes.py, test_sync.py (H1/PIN) and the LAN gate tests pass unchanged. sync.py's diff is empty.
- **Cross-language.**
  - Windows writes a golden 6-field code (fake key, `100.64.0.10:8765`) to a fixture. A new case in android/test/tailscale_pairing.mjs parses it and asserts `tail === 'http://100.64.0.10:8765'`.
  - A second case runs the parser extracted verbatim from `git show b81b649:android/src/core/sync.js` and asserts that p[5] is ignored.
  - A fake-HTTP case: 503 `tailscale_off` on the tail address falls back to LAN, while `disabled` still stops.
  - run.mjs:672-710 and export_parity.mjs:159-199 stay green (android_quick).
- **Manual acceptance (owner, after release).** QR pair at home, turn phone Wi-Fi off with Tailscale on and sync, then turn the switch off and confirm away-from-home sync fails while home sync still works.

## 10. Rollout
1. Claim the backend/screens area with work_lock.py, branch from main, implement, run check_all (windows plus android_quick).
2. Release as Windows 2.8.4 with release notes and owner steps. No Android release.
3. The owner installs Tailscale, turns on the switch, scans the QR once and runs the acceptance test.
4. Optional Android 1.0.19 UX polish later, as a separate approval.
5. After publishing, clean up worktrees and temp test homes.

## 11. Not included
No relay (RELAY_RELEASE_ENABLED stays false). No new cloud service. No MagicDNS. No firewall or netsh calls. No admin rights. No helper script, .bat file or second process. No change to sync.py, lan.py, phone_access.py or the installer. No phone-browser UI over the tailnet. No PIN over the tailnet. No address push through `hello`. No protocol version bump. No editable address on Android.

## 12. Risks
- PIN re-pairing on 1.0.18 silently clears manual_base (sync.js:122, 157). Mitigation: Windows UI text and the per-device "last sync" line; a full fix needs 1.0.19.
- If the tailnet IP changes (node removed or Tailscale reinstalled), phones need a new scan. At home they keep working, so the owner may only notice when away. Mitigation: the address-changed banner.
- A Windows Firewall block rule from a once-denied prompt overrides Tailscale-In (assumption). The app cannot detect it without admin rights; covered by the help tip.
- The CLI may be refused for a different Windows user than the one who connected Tailscale (assumption). The result is a clear not_connected status, never a wrong bind.
- Each sync can take up to 5 s longer while the tailnet is down (sync.js:243).
- A PC that is asleep or closed looks the same to the phone as Tailscale being off.
- Not checked: whether QR re-pairing an already-paired phone replaces or duplicates its device record (20 max). Verify during implementation and, if needed, document revoking the old entry.

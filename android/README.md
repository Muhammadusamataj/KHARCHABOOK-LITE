# KharchaBook Lite for Android

Offline-first companion to **KharchaBook Lite for Windows**. The Windows PC keeps the authoritative books.
The phone keeps a read-only copy of the registers, lets the owner add entries and receipts anywhere, and
sends them to the PC when both are on the same Wi-Fi. It is not a second accounting system.

Read `AGENTS.md` first if you are an AI assistant continuing this work.

## What it does (version 1.0.0)

- View and search registers offline (last synced copy).
- Add single or multi-line vouchers offline: date, voucher number, description, category, sub-category,
  quantity, unit, rate, amount, expense or adjustment.
- Attach receipts from the camera or a file (JPG, PNG, WebP, PDF; 25 MB each). The exact bytes are kept and hashed.
- Statuses: Pending, Waiting for computer, Synced, Failed, Conflict, Not on computer, Voucher number pending.
- Sync on app open/resume, every minute in the foreground, after saving, and with **Sync now**. No background sync.
- Unsynced phone entries can be edited or deleted. Anything on the PC is read-only here.
- Settings: pair by QR (or typed code), Software Updates from a signed ZIP or from the paired PC.

## Layout

| Path | Purpose |
|---|---|
| `src/core/store.js` | Phone database schema and rules (`rows` = PC copy, `local` = phone entries, never mixed) |
| `src/core/sync.js` | Sync engine: pairing, sealed requests, push, receipts, pull, restore review, discovery |
| `src/core/crypto.js` | AES-256-GCM envelope helpers |
| `src/core/update.js` | Signed update checks (Ed25519 list, APK hash, package, version, certificate) |
| `src/platform.js` | Android adapters: SQLite plugin, native HTTP, files, camera, QR |
| `src/main.js`, `www/` | Screens and styles |
| `android/` | Native project; `KbUpdatePlugin.java` opens Android's installer for a verified APK |
| `tools/release_tool.py` | Builds and signs the Android update list |
| `test/` | Tests that run on Windows (see below) |

## Build (Windows)

Needs Node 22+, Android Studio (its bundled JDK 21 and the Android SDK 36), and for release builds the
private keystore, which is **not** in this source.

```powershell
npm install
$env:JAVA_HOME='C:\Program Files\Android\Android Studio\jbr'
$env:ANDROID_HOME="$env:LOCALAPPDATA\Android\Sdk"
$env:KB_ANDROID_KEYSTORE_PROPS='<private folder>\keystore.properties'   # release signing only
npm run sync                                   # bundle web code and copy it into android/
cd android; .\gradlew.bat assembleRelease      # -PkbVersionCode=101 -PkbVersionName=1.0.1 for a new version
```

Output: `android\app\build\outputs\apk\release\app-release.apk`. Minimum Android 8 (API 26).

## Signed update package

```powershell
python tools\release_tool.py publish --key <private>\kharchabook-android-update-signing-key.pem `
   --apk android\app\build\outputs\apk\release\app-release.apk --dest "<stage>\KharchaBook Android Updates" --notes "..."
python tools\release_tool.py verify --dest "<stage>\KharchaBook Android Updates" --pubkey <base64 public key>
```

Zip the `KharchaBook Android Updates` folder. On the phone: Settings › Software Updates › Choose update file.
Or copy the folder's contents into the PC's `<KharchaBookLite data>\AndroidUpdates` and use **Check the computer**.
The public key compiled into the app is in `src/update_key.js`. Every new version must have a higher
version code and be signed with the same release keystore, or Android refuses the update.

## Tests (run on Windows, disposable data only)

```powershell
node --no-warnings test\run.mjs <python.exe with cryptography> <KharchaBook Windows source folder>   # 15 integration tests
node --no-warnings test\update.mjs                                                                  # 6 update-check tests
node --no-warnings test\staged.mjs "<stage>\KharchaBook Android Updates"                            # signer/verifier interop
node --no-warnings test\lan.mjs http://127.0.0.1:<port>      # against a running disposable server with phone access on
node --no-warnings test\preview.mjs                          # developer preview of the screens in a desktop browser
```

`test/run.mjs` drives the real `src/core` code against the real Windows server code. Only the SQLite driver
(node:sqlite) and HTTP client are substituted. Anything that needs the Android plugins themselves (on-device
SQLite, camera, QR scanner, file picker, installer) must be tested on a physical phone.

## Security notes

- LAN traffic is plain HTTP carrying only AES-256-GCM ciphertext. Key exchange happens through the QR code
  shown on the PC screen. There is no forward secrecy: someone who later obtains a phone's device key and
  has recorded old traffic could read it.
- The device key is stored in the app's private database (not the Android Keystore). `allowBackup` is off.
- Private keys live outside this tree. Never add `*.jks`, `*.pem` or `keystore.properties` to source or ZIPs.

## New Entry regression

Run `node test/screens.mjs <python.exe> <Windows source folder> <Playwright package folder>` on Windows with Edge installed. The test drives the real UI with browser substitutes for Android plugins. The saved fix initializes the default category before the entry state calls its blank-line factory. The shipped 1.0.0 and 1.0.1 APKs still contain the previous order. See the development-root HANDOFF.txt for exact current evidence and remaining device gates.

## Build Android 1.0.2 from this source

With the existing Android release signing configuration, run `npm ci` and `npm run sync` from the source root. Then run the following from the `android` subdirectory in PowerShell.

```powershell
.\gradlew.bat assembleRelease '-PkbVersionCode=102' '-PkbVersionName=1.0.2'
```

The signed release uses package `com.kharchabook.lite`, version code 102 and update manifest sequence 3. See HANDOFF.txt for the test evidence.

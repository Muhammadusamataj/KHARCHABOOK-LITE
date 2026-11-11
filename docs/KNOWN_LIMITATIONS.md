# Known limitations — KharchaBook Lite 2.3.0

## Not verified on a physical Windows PC
All Windows testing ran under Wine with the real installers and exe. The following can't be tested there and **must be checked once on Windows 10 and Windows 11**:
1. **The app window.** Wine has no Edge, so these are untested:
   - first run maximized with the taskbar visible;
   - size, position and maximized state restored;
   - an off-screen window recovered after a monitor is unplugged;
   - a second launch focusing the first window;
   - per-monitor DPI scaling;
   - right-click and shortcut suppression inside Edge.

   The placement calculation and monitor enumeration are unit-tested, and the fallback path (no Edge → default browser) runs under Wine.
2. **Google Drive for Desktop.** Backups are written and verified in the Drive folder, but the upload itself was never observed. The app doesn't claim uploads (by design).
3. **DPAPI** protection of the backup password. Wine's implementation was used; on Windows the password is tied to the Windows user.
4. **Interrupted update.** A power cut or kill while the installer copies files was not simulated. The installer restores the previous version on a copy error or `.onInstFailed`, but this path was not triggered in tests. A cleanly failing installer was tested. Data is never at risk either way: installers don't touch the data folder, and a verified backup is made before every update.
5. **Windows Firewall / SmartScreen.**
   - Phone access may trigger a one-time "Allow on private networks" prompt.
   - The installer isn't Authenticode-signed, so SmartScreen shows "More info › Run anyway". Update packages are signed (Ed25519) independently of this.

## Bills & receipts (2.3)
- **PDF preview inside the viewer** relies on Edge's built-in PDF viewer. It was not visible in the automated (headless) browser used for testing, where only the PDF frame was checked. **Open** and **Download** always work. On phones, PDFs open in the phone's own viewer.
- **iPhone HEIC photos** aren't accepted. Take Photo in the browser normally delivers JPEG; otherwise set the camera to "Most Compatible".
- **Size limits:** 25 MB per file and 30 files per entry. Larger photos can be sent with **Compress photos** turned on.
- **PDF safety check:** PDFs with launch actions or JavaScript are refused. A rare e-invoice may need to be printed to PDF again.
- **Camera on the phone** uses the browser's file-capture prompt. A live in-app camera preview isn't available over plain-HTTP Wi-Fi access, by design.
- **Going back to 2.2.1** hides receipts, and 2.2.1 backups don't include receipt files (see UPGRADE_GUIDE).
- **Removed receipts** can be recovered for 30 days. After that the record is purged, and the file is deleted when nothing else uses it. Backups made before then still contain it.
- **Not tested on a real phone camera:** the phone path was tested with a mobile-emulated browser (file capture attribute, previews, upload) and real uploads over the LAN listener.

## Design limits
- **Release key handling is manual.** The private key exists in one place, delivered to you. Losing it means shipping a new build with a new public key by installer. There is no key-rotation-by-update.
- **Update source checks happen at most daily**, plus on demand. There is no push notification.
- **An HTTPS update source** goes through the same signature checks, but was tested with the folder source only. HTTPS was unit-tested with offline or failure responses.
- **Encrypted backups can't be opened without the password.** There's no recovery.
- **Fixed categories only** applies to entries made on this PC and phones. Imports and restores may still bring new categories, which are added so history isn't lost.
- **Sub-categories** are one level deep.
- **Phone access** is LAN-only: plain HTTP on your own Wi-Fi, protected by passcode and session. It is not meant for public networks.
- **Two PCs** don't sync live. Changes move by transfer file (merge or replace).
- **Rate** is optional and informational. The amount is always the stored value, and qty × rate only pre-fills it.
- **Excel export** is deliberately unchanged, so sub-category and rate aren't in the Excel file. They are in the PDF and the app.

## Out of scope (by request)
- No link or shared code with Construction Brain.
- No mandatory accounts or cloud services. Everything works offline.

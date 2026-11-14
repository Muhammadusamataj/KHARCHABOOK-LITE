# Publishing KharchaBook updates — administrator guide

KharchaBook installs an update only if it is **signed with your private release key** and is **newer** than the installed version. These are the steps to publish one.

## 0. One-time setup
- **Release signing key**
  - The key `kharchabook-release-signing-key.pem` was delivered separately, outside the source ZIP. It matches the public key built into 2.2 (`TRUSTED_KEYS` in `updates.py`).
  - Keep it **secret** and **backed up offline**: a USB stick in a drawer, plus a password manager. Never put it in the update folder, in Google Drive, or in the source code.
  - It has no passphrase. To add one:
    `python -c "from cryptography.hazmat.primitives import serialization as s;k=s.load_pem_private_key(open('kharchabook-release-signing-key.pem','rb').read(),None);open('key-protected.pem','wb').write(k.private_bytes(s.Encoding.PEM,s.PrivateFormat.PKCS8,s.BestAvailableEncryption(input('passphrase: ').encode())))"`
  - The release tool then asks for the passphrase, or reads it from `KB_SIGNING_PASSPHRASE`.
  - **If the key is lost**, run `release_tool.py keygen` to make a new one, add its public key to `TRUSTED_KEYS`, and ship that build by installer. Existing installs accept only keys they already know.
  - **If the key leaks**, the steps are the same, and you also remove the old public key from `TRUSTED_KEYS` in the next release.
- **Update folder**
  - Create a folder in Google Drive and share it **read-only** with the PCs, e.g. `G:\My Drive\KharchaBook Updates`.
  - On each PC: Settings › Software Updates › **Choose Folder…** → that folder.
  - An HTTPS web address works the same way: upload the same three files to a web server.
- **Publishing tools:** Python 3.10+ and `pip install cryptography` on the computer you publish from.

## 1. Build the new version
1. Set `VERSION='2.2.1'` in `app.py`.
2. Build:
   - Windows: `BUILD_INSTALLER_WINDOWS.bat`
   - Linux: `packaging/build_installer_linux.sh`, with `-DVERSION=2.2.1` passed to makensis.

   This produces `dist\KharchaBook-Lite-Setup-2.2.1.exe`.
3. If the data format changed, raise `SCHEMA_VERSION` in `store.py`, and publish with `--schema N`. Older apps that can't handle the new format won't be offered the update.
4. Test the installer on one PC by hand first.

## 2. Publish to Beta (testers)
```
python packaging/release_tool.py publish --key kharchabook-release-signing-key.pem ^
   --installer dist\KharchaBook-Lite-Setup-2.2.1.exe --version 2.2.1 --channel beta ^
   --notes notes-2.2.1.txt --dest "G:\My Drive\KharchaBook Updates"
```
This copies the installer into the folder and verifies the copy. It then writes `kharchabook-updates.json` (the list of releases, each with SHA-256, size, channel, notes and data format) and `kharchabook-updates.json.sig` (the Ed25519 signature). Every publish increases the **sequence** number.

PCs on the **Beta** channel see the update at their next check (daily) or when someone clicks **Check for Updates**.

## 3. Promote to Stable
```
python packaging/release_tool.py promote --key KEY.pem --version 2.2.1 --dest "G:\My Drive\KharchaBook Updates"
```

## 4. Withdraw a bad release
```
python packaging/release_tool.py withdraw --key KEY.pem --version 2.2.1 --dest "G:\My Drive\KharchaBook Updates"
```
PCs that haven't installed it stop seeing it. To fix PCs that did install it, publish 2.2.2. Downgrades aren't offered, by design; users can go back with **Go back to previous version**.

## 5. Check the folder at any time
```
python packaging/release_tool.py verify --dest "G:\My Drive\KharchaBook Updates"
```

## What happens on each PC
1. **Check:** reads the manifest and verifies the signature against the built-in keys. It refuses the manifest if:
   - it is unsigned, edited, or signed with another key;
   - it is older than one already seen (replay protection);
   - the release is not newer, is the wrong channel, or needs a newer data format.
2. **Download:** the installer is copied into the app's private `Updates` folder, then its size and SHA-256 are checked. A file that doesn't match is deleted.
3. **Install,** only when the user clicks *Install*:
   - the SHA-256 is checked again;
   - a verified backup is saved to `Backups\Safety\Before update to …`;
   - the app closes and the installer runs silently;
   - the app re-opens and reports *Updated to 2.2.1*.

   If the installer fails, the old version re-opens and says so. The installer itself keeps the previous version for **Go back**.

## Rules
- Use a simple installer file name, like `KharchaBook-Lite-Setup-2.2.1.exe`. Paths and odd characters are rejected.
- Never edit `kharchabook-updates.json` by hand. Doing so breaks the signature and every PC will refuse it, which is intended.
- Code-signing the `.exe` with an Authenticode certificate is separate, and recommended so SmartScreen doesn't warn. The update signature protects the update channel either way.

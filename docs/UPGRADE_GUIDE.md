# Upgrading to KharchaBook Lite 2.3 (and 2.2)

## 2.2.x → 2.3.0 (bills & receipts)
- **Recommended:** Settings › Software Updates › Check for Updates › Download › Install & Restart. KharchaBook makes a verified backup first. Running `KharchaBook-Lite-Setup-2.3.0.exe` directly also works.
- **On first start**, 2.3 takes a snapshot (`Before upgrade (data v3) …`) and adds the `attachments` table. Nothing else in your data changes. Receipt files go into a new `Attachments` folder next to your data.
- **Going back to 2.2.1** (Software Updates › Go back) works: 2.2.1 opens the data and can keep saving, and receipt files are left untouched on disk. But while you are on 2.2.1:
  - receipts aren't shown;
  - 2.2.1 backups don't contain receipt files. Restoring such a backup in 2.3 on the same PC keeps your receipts; on another PC they are missing.

  **Make transfer files with 2.3.**
- Update to 2.3 on **every PC** that exchanges transfer files. 2.2 refuses 2.3 backups ("made by a newer KharchaBook") rather than silently dropping receipts.

# Upgrading to KharchaBook Lite 2.2

## For users

1. **Optional:** in your current version, go to Settings › Backup & Transfer and click **Back Up Now**. The installer makes its own safety copy anyway.
2. Run `KharchaBook-Lite-Setup-2.2.0.exe`. You don't need administrator rights, internet or Python.
3. The installer:
   - closes KharchaBook if it's open;
   - copies your data to `%USERPROFILE%\KharchaBookLite\Backups\Safety\Before update to 2.2.0 …`, and stops without changing anything if it can't;
   - keeps the old version in `…\Programs\KharchaBook Lite\previous` so you can go back;
   - installs 2.2. If copying files fails, it puts the previous version back.
4. On first start, 2.2 makes another snapshot (`Before upgrade (data v2) …`) and upgrades the data format from 2 to 3. The upgrade only adds:
   - a `categories` table, filled with the default lists **plus every category your entries already use**;
   - two new columns on entries: `subcategory` (empty) and `rate` (empty).

   No entry is changed, re-categorised or deleted.
5. Your 2.1 backup folder is carried over:
   - a Google Drive, OneDrive or Dropbox folder becomes the **Google Drive** destination;
   - any other folder becomes **This computer**.

   The schedule is kept as it was.

**Upgrading from 1.x / 2.0:** run the 2.2 installer directly. The data goes through formats 0 → 2 → 3 in one start, with a snapshot first. This was tested with a real v1 database of 33 entries.

## Going back
- Settings › Software Updates › **Go back to 2.1.0**, or reinstall 2.1.0 over 2.2.
- 2.1 opens and writes a 2.2 database (tested), because nothing it relies on was removed. Sub-categories and rates are kept in the file but 2.1 doesn't show them.
- To restore a safety copy, use Settings › Backup & Transfer › Restore and choose the file in `Backups\Safety`.

## Signed updates after 2.2
2.2 is the first version that can update itself. To use it, choose Settings › Software Updates › **Choose Folder…** and select the shared update folder your administrator gives you, for example `G:\My Drive\KharchaBook Updates`. 2.2 doesn't update itself until a source is set.

## For administrators: building 2.2
- Windows: `BUILD_INSTALLER_WINDOWS.bat`
- Linux cross-build: `bash packaging/build_installer_linux.sh`

New dependency: `cryptography` (≥ 42), used for backup encryption and update signatures. The PyInstaller spec includes it.

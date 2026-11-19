# Backup & Restore guide — KharchaBook Lite 2.3

Everything here is in **Settings › Backup & Transfer**.

## Where backups go
| Destination | Default | Notes |
|---|---|---|
| **This computer** | `%USERPROFILE%\KharchaBookLite\Backups` (on) | Choose any folder, for example a USB drive. |
| **Google Drive** | off | Choose a folder inside Google Drive for Desktop, e.g. `G:\My Drive\KharchaBook Backups`. |

Each destination has its own switch, folder, "Keep" count (old copies are deleted after that) and **Password-protect** option. Two destinations can't use the same folder.

**How a backup is made**
1. One snapshot is taken with SQLite's backup API, so it's safe while the app is running. It is then integrity-checked and packed as a `.kbackup` file containing the database, a manifest, counts and a SHA-256.
2. The file is copied to each destination as follows:
   - free space is checked;
   - it is written as `*.part`, flushed to disk and read back;
   - the SHA-256 is compared;
   - the file is renamed into place;
   - old copies beyond "Keep" are removed.
3. If a destination isn't available (USB unplugged, Google Drive not running, folder missing), only that destination fails. KharchaBook does **not** create a substitute folder. It retries after 5 min, 15 min, 1 h, then every 3 h, and the other destination carries on normally.
4. The live database is never synced or copied directly. Only finished backup files are written, so cloud sync can't damage it.

**What "Google Drive" status means**
- *Saved in your Drive folder*: the file is complete in the folder. Google Drive for Desktop uploads it in the background.
- *Waiting*: Google Drive doesn't seem to be running, so the upload will happen when it starts.
- KharchaBook **cannot see** whether the upload has finished, so it never says "uploaded". To be sure, check the Drive icon in the taskbar.

## Bills & receipts in backups (2.3)
- **Every** backup, Google Drive copy, transfer file and safety copy contains the receipt files, not only their records. Removed receipts that can still be recovered are included too.
- **How a backup with receipts is made:**
  - the database snapshot is taken first;
  - every receipt file it refers to is copied into the backup, and its SHA-256 is checked while copying.
- If a receipt file is **missing or changed** on disk, the backup is **not written** and you see why. To find and fix the problem, open Settings › Data & History › **Check Receipts**: restore the file from an older backup, or remove the broken record.
- **On restore**, every receipt is unpacked and checked. A damaged, incomplete or interrupted backup is refused before anything on this PC changes.
- **Merging** matches receipts by their permanent ID. Merging the same transfer file again adds nothing, and identical files are stored once.
- **Large collections:** free space is checked first. Encrypted backups are encrypted in 4 MB pieces, so memory use stays low.
- **Older backups:**
  - 2.2 backups (no receipts) restore normally;
  - a backup made by **2.2 after going back from 2.3** has receipt *records* but no files. KharchaBook keeps the receipts already on this PC and drops the others from the list, so nothing is left pointing at a missing file.

## Schedule
- Hourly, daily (default), weekly or off. A backup only runs when something has changed.
- **When closing KharchaBook**: on by default, only if something changed since the last backup, and only to destinations that need it.
- **Back Up Now** runs in the background, so you can keep working. Two backups never run at the same time.

## Password protection (optional)
- Set a password under **Backup password**, then tick **Password-protect** on a destination. Turning it on for the Google Drive copy is recommended.
- Files are encrypted with AES-256-GCM using a key derived from your password with scrypt. The file then contains no readable database.
- The password is stored protected by Windows (DPAPI) for this Windows user only, so other users and other PCs can't read it.
- **If you forget the password, encrypted backups can't be opened.** Keep it somewhere safe. Unencrypted local backups are unaffected.

## Moving to another PC (transfer)
1. On the old PC, click **Save Transfer File…**. You can add a password if you'll send the file by email, WhatsApp or Drive.
2. Install KharchaBook on the new PC. Choose **Restore or transfer** on the welcome screen, or double-click the `.kbackup` file.
3. If the file is password-protected, enter the password. A wrong password is refused and nothing changes.
4. Choose one of these:
   - **Merge** adds what's new and never removes anything. The preview shows:
     - new entries;
     - entries already here;
     - possible duplicates (same date, description and amount — skipped);
     - entries deleted on this PC (not brought back);
     - entries changed on both PCs. For each of these, choose *Keep this PC's* or *Use the backup's*.
   - **Replace** makes this PC an exact copy of the file. It asks for confirmation first.
5. A safety copy is always saved first. The result screen shows exact counts and an **Undo** button.

**What travels:** registers, entries, vouchers, history, **bills & receipts**, categories and sub-categories, entry and report preferences, theme, and report branding.

**What stays on each PC:** window size and position, backup folders and schedule, the backup password, phone access, and the update source and channel.

**Merging the same file twice** doesn't add anything or change totals. Every entry has a stable ID.

## Restoring from a backup
Click **Restore…** and pick any `.kbackup` file, including files in `Backups\Safety` and raw `.sqlite3` files from v1 or v2.0. The steps are the same as for a transfer. Damaged or incomplete files are refused with a plain explanation, and your data is untouched.

## Safety copies (automatic)
Saved in `Backups\Safety` before every restore, merge, import, data-format upgrade and software update.

## Disposable restore drill

1. Keep the live app and original backups in place. Launch a separate KharchaBook test profile with a fresh KHARCHABOOK_HOME and an unused port. Confirm its data path under Settings → Data & History before choosing any file.
2. In that test profile, create a sample Plot register with a voucher, receipt and independent supporting document. Save a backup to the test directory. Verify it from Settings → Backup & Recovery.
3. Open the backup in a second fresh test profile. Check the preview timestamp, register names, counts, dates, totals and attached document counts. Use Replace only in the empty test profile.
4. Compare original vouchers, amounts, dates and receipt/document hashes with the sample. Merge the same file twice and verify that no expenses or supporting documents duplicate.
5. Close the test app and record the result. Repeat a restore drill for a real backup only on an isolated profile and with the owner's authorization.

### Automatic daily recovery points

Local automatic recovery files can reference verified attachment objects stored next to them in the After Save folder under Attachment Objects. Keep the recovery file and object directory together if copying them. The application verifies each required object's fingerprint before restoring. Daily checkpoint rotation leaves the shared object directory alone. Manual, transfer and mandatory pre-upgrade backups still include every referenced attachment and can be moved independently.

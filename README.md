# iPhone Backup Auditor

A local, read-only macOS command-line tool for auditing an iPhone backup created with Finder.

It inventories photo-related records in an iOS backup's `Manifest.db`, checks whether corresponding backup files exist, optionally exports matching media into a separate output folder, and writes CSV/JSON audit reports.

## What it does

- Reads an existing local iPhone backup.
- Detects encrypted backups and stops rather than pretending it can inspect their contents.
- Queries `Manifest.db` for photo-library, camera-roll, thumbnail, and media-related records.
- Checks file presence and calculates SHA-256 hashes for discovered files.
- Optionally copies matching media to a separate export folder.
- Produces a machine-readable JSON report and a CSV inventory.
- Preserves the source backup. The tool does not write to it.

## What it does not do

- It does not bypass an iPhone passcode or backup encryption.
- It does not jailbreak or modify the iPhone.
- It cannot guarantee recovery of permanently deleted photos.
- It cannot prove that a photo once existed solely because a database reference is absent.
- It does not claim that every thumbnail or media asset is recoverable. Results depend on what the specific backup contains and what Finder included in it.

## Requirements

- macOS
- Python 3.10 or newer
- A local iPhone backup created by Finder

No third-party Python packages are required.

## 1. Create a backup using Finder

1. Connect your iPhone to your Mac.
2. Open Finder and select the iPhone in the sidebar.
3. Under **General**, select **Back up all of the data on your iPhone to this Mac**.
4. If you use an encrypted backup, retain the backup password. This first version detects encrypted backups but does not decrypt them.
5. Select **Back Up Now** and wait for Finder to finish.
6. Do not move, rename, or edit the backup folder while the audit is running.

Typical backup location:

```text
~/Library/Application Support/MobileSync/Backup/
```

A backup folder usually has a long hexadecimal name. Select the folder containing `Manifest.db`, `Manifest.plist`, and `Info.plist`.

## 2. Run the auditor

From Terminal:

```bash
cd iphone-backup-auditor
python3 -m pip install -e .
iphone-backup-auditor --help
```

Audit a backup:

```bash
iphone-backup-auditor audit \
  --backup "$HOME/Library/Application Support/MobileSync/Backup/PASTE_BACKUP_FOLDER_NAME" \
  --output "$HOME/Desktop/iPhone-Audit"
```

Audit and export discovered media:

```bash
iphone-backup-auditor audit \
  --backup "$HOME/Library/Application Support/MobileSync/Backup/PASTE_BACKUP_FOLDER_NAME" \
  --output "$HOME/Desktop/iPhone-Audit" \
  --export-media
```

Or use the convenience launcher:

```bash
./run_audit.command
```

The launcher asks for the backup path and output path, then starts an audit. You may need to allow Terminal to access the MobileSync backup folder in macOS Privacy & Security settings.

## 3. Output

The output folder contains:

- `audit_report.json` — summary, backup metadata, counts, warnings and run details.
- `media_inventory.csv` — one row per matching manifest record, including path, domain, presence and SHA-256 where available.
- `exported_media/` — created only when `--export-media` is used.

Exported files are copied. The source backup is not changed.

## 4. GitHub upload

Create a new GitHub repository, for example `iphone-backup-auditor`, then upload the contents of this project.

Or, from this folder:

```bash
git init
git add .
git commit -m "Initial iPhone backup auditor"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/iphone-backup-auditor.git
git push -u origin main
```

Replace `YOUR-USERNAME` with your GitHub username.

## Safety and evidence handling

- Run against a completed backup, not a live backup in progress.
- Keep an untouched copy of the original backup.
- Store reports and exports in a separate output folder.
- Record the backup folder name and audit date when documenting findings.
- A SHA-256 value in the CSV is calculated from the bytes actually read from the backup file. It is an integrity reference for that read, not proof of when the original media was created.
- This tool does not alter backup contents, database rows, or device settings.

## Limitations and interpretation

The iOS backup manifest is not a complete forensic image of the phone. Some media may be excluded, optimized in iCloud, omitted by backup rules, or stored in formats and domains this version does not recognize. Encrypted backups require a separate, carefully validated decryption workflow. The tool intentionally does not attempt password guessing or encryption bypass.

The presence of a record is not proof that the underlying image is intact. A missing file is reported as missing, not silently ignored. A missing record does not prove that a photo was never on the device.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT. See `LICENSE`.

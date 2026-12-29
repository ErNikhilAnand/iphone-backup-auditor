from __future__ import annotations

import csv
import hashlib
import json
import plistlib
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MEDIA_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".heic", ".heif", ".tif", ".tiff",
    ".gif", ".bmp", ".dng", ".raw", ".mov", ".mp4", ".m4v",
    ".avi", ".3gp", ".aae"
}
PHOTO_TERMS = (
    "camera", "photo", "photos", "dcim", "thumbnail", "thumb",
    "moment", "asset", "media", "recentlydeleted", "recently_deleted",
    "deleted"
)

def _load_plist(path: Path) -> dict[str, Any]:
    try:
        with path.open("rb") as f:
            value = plistlib.load(f)
        return value if isinstance(value, dict) else {}
    except Exception:
        return {}

def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def _matches(domain: str, relative_path: str) -> bool:
    combined = f"{domain}/{relative_path}".lower()
    suffix_match = Path(relative_path).suffix.lower() in MEDIA_EXTENSIONS
    term_match = any(term in combined for term in PHOTO_TERMS)
    return suffix_match or term_match

def _safe_export_name(file_id: str, relative_path: str) -> str:
    suffix = Path(relative_path).suffix.lower()
    if not suffix or len(suffix) > 12:
        suffix = ".bin"
    return f"{file_id}{suffix}"

def audit_backup(backup: Path, output: Path, export_media: bool = False) -> dict[str, Any]:
    backup = backup.expanduser().resolve()
    output = output.expanduser().resolve()

    if not backup.is_dir():
        raise ValueError(f"Backup folder does not exist or is not a directory: {backup}")

    manifest_db = backup / "Manifest.db"
    manifest_plist_path = backup / "Manifest.plist"
    info_plist_path = backup / "Info.plist"

    if not manifest_db.is_file():
        raise ValueError("Manifest.db was not found. Select the actual backup folder, not its parent.")

    manifest = _load_plist(manifest_plist_path)
    info = _load_plist(info_plist_path)
    encrypted = bool(manifest.get("IsEncrypted", False))

    if encrypted:
        raise ValueError(
            "This backup is marked as encrypted. This version will not attempt decryption. "
            "Use an authorized, separately validated decryption workflow, then audit an accessible copy."
        )

    output.mkdir(parents=True, exist_ok=True)
    export_dir = output / "exported_media"
    if export_media:
        export_dir.mkdir(parents=True, exist_ok=True)

    # Open the manifest in read-only mode. Do not create or modify SQLite journal files.
    uri = manifest_db.as_uri() + "?mode=ro&immutable=1"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row

    try:
        tables = {
            row["name"] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        if "Files" not in tables:
            raise ValueError("Manifest.db does not contain the expected Files table.")

        columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(Files)")
        }
        required = {"fileID", "domain", "relativePath"}
        if not required.issubset(columns):
            raise ValueError(f"Files table schema is not recognized. Found columns: {sorted(columns)}")

        select_cols = ["fileID", "domain", "relativePath"]
        if "flags" in columns:
            select_cols.append("flags")

        query = f"SELECT {', '.join(select_cols)} FROM Files"
        rows = conn.execute(query).fetchall()

        inventory = []
        counts = {
            "manifest_rows_scanned": len(rows),
            "photo_related_records": 0,
            "files_found": 0,
            "files_missing": 0,
            "files_exported": 0,
            "hash_errors": 0,
        }

        for row in rows:
            file_id = str(row["fileID"] or "")
            domain = str(row["domain"] or "")
            relative_path = str(row["relativePath"] or "")
            if not _matches(domain, relative_path):
                continue

            counts["photo_related_records"] += 1
            # iOS backup payload files are normally stored under <first-two>/<fileID>.
            payload = backup / file_id[:2] / file_id if len(file_id) >= 2 else backup / file_id
            exists = payload.is_file()
            digest = ""
            size = None
            status = "missing"

            if exists:
                counts["files_found"] += 1
                status = "present"
                try:
                    size = payload.stat().st_size
                    digest = _sha256(payload)
                except OSError:
                    counts["hash_errors"] += 1
                    status = "present_hash_error"

            exported_path = ""
            if export_media and exists:
                destination = export_dir / _safe_export_name(file_id, relative_path)
                try:
                    # Copy only; never move or alter the source payload.
                    shutil.copy2(payload, destination)
                    exported_path = str(destination)
                    counts["files_exported"] += 1
                except OSError as exc:
                    status = f"{status}_export_error"
                    exported_path = f"ERROR: {exc}"

            inventory.append({
                "file_id": file_id,
                "domain": domain,
                "relative_path": relative_path,
                "status": status,
                "size_bytes": size,
                "sha256": digest,
                "exported_path": exported_path,
                "flags": row["flags"] if "flags" in row.keys() else None,
            })

            if not exists:
                counts["files_missing"] += 1
    finally:
        conn.close()

    now = datetime.now(timezone.utc).isoformat()
    report = {
        "tool": "iPhone Backup Auditor",
        "tool_version": "1.0.0",
        "audit_timestamp_utc": now,
        "backup_path": str(backup),
        "backup_folder_name": backup.name,
        "backup_encrypted": encrypted,
        "device_name": info.get("Device Name"),
        "product_type": info.get("Product Type"),
        "product_version": info.get("Product Version"),
        "serial_number_present_in_info_plist": bool(info.get("Serial Number")),
        "counts": counts,
        "interpretation": [
            "This is an inventory of matching records exposed by this backup manifest.",
            "A present record does not guarantee that the payload is a valid or viewable media file.",
            "A missing payload is reported as missing and is not treated as recovered.",
            "Absence of a record does not prove that the media never existed on the device.",
            "Recently Deleted references are reported only when matching records are exposed by this backup."
        ],
        "limitations": [
            "Encrypted backups are not decrypted by this version.",
            "iOS backups may omit, optimize, or exclude some media.",
            "Media classification uses path/domain terms and file extensions; false positives and omissions are possible.",
            "The tool does not recover permanently deleted photos."
        ],
    }

    report_path = output / "audit_report.json"
    csv_path = output / "media_inventory.csv"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    fieldnames = [
        "file_id", "domain", "relative_path", "status",
        "size_bytes", "sha256", "exported_path", "flags"
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(inventory)

    return {
        "report": report,
        "report_path": str(report_path),
        "inventory_path": str(csv_path),
        "inventory_rows": len(inventory),
    }

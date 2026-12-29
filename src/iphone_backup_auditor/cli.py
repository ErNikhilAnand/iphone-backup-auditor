from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from .audit import audit_backup

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="iphone-backup-auditor",
        description="Read-only audit of photo-related records in a local iPhone backup."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    audit = sub.add_parser("audit", help="Audit a Finder backup folder.")
    audit.add_argument("--backup", required=True, help="Path to the backup folder containing Manifest.db.")
    audit.add_argument("--output", required=True, help="Separate folder for reports and optional exports.")
    audit.add_argument("--export-media", action="store_true", help="Copy matching payloads into exported_media.")
    return parser

def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        result = audit_backup(
            Path(args.backup),
            Path(args.output),
            export_media=args.export_media
        )
        counts = result["report"]["counts"]
        print("Audit completed.")
        print(json.dumps(counts, indent=2))
        print(f"Report:    {result['report_path']}")
        print(f"Inventory: {result['inventory_path']}")
        return 0
    except Exception as exc:
        print(f"AUDIT NOT COMPLETED: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())

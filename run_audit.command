#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
echo "iPhone Backup Auditor"
echo
read -r -p "Full path to the iPhone backup folder: " BACKUP_PATH
read -r -p "Output folder (e.g. ~/Desktop/iPhone-Audit): " OUTPUT_PATH
BACKUP_PATH="${BACKUP_PATH/#\~/$HOME}"
OUTPUT_PATH="${OUTPUT_PATH/#\~/$HOME}"
python3 -m iphone_backup_auditor audit --backup "$BACKUP_PATH" --output "$OUTPUT_PATH" --export-media
echo
echo "Finished. Press Enter to close."
read -r

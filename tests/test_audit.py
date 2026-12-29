import sqlite3
import tempfile
import unittest
from pathlib import Path
from iphone_backup_auditor.audit import audit_backup

class AuditTests(unittest.TestCase):
    def test_audit_finds_and_exports_photo_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            backup = base / "backup"
            output = base / "out"
            (backup / "ab").mkdir(parents=True)
            (backup / "Info.plist").write_bytes(b"")
            (backup / "Manifest.plist").write_bytes(b"")
            payload = backup / "ab" / "ab123"
            payload.write_bytes(b"test-image-payload")

            db = sqlite3.connect(backup / "Manifest.db")
            db.execute("CREATE TABLE Files (fileID TEXT, domain TEXT, relativePath TEXT, flags INTEGER)")
            db.execute(
                "INSERT INTO Files VALUES (?, ?, ?, ?)",
                ("ab123", "CameraRollDomain", "Media/DCIM/100APPLE/IMG_0001.JPG", 1)
            )
            db.commit()
            db.close()

            result = audit_backup(backup, output, export_media=True)
            self.assertEqual(result["report"]["counts"]["photo_related_records"], 1)
            self.assertEqual(result["report"]["counts"]["files_found"], 1)
            self.assertEqual(result["report"]["counts"]["files_exported"], 1)
            self.assertTrue((output / "audit_report.json").is_file())
            self.assertTrue((output / "media_inventory.csv").is_file())
            self.assertEqual(len(list((output / "exported_media").iterdir())), 1)

if __name__ == "__main__":
    unittest.main()

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from supren import cleanup
from supren import config as config_mod

REAL_CONFIG = Path(__file__).resolve().parents[1] / "supren.json"


class TestCleanup(unittest.TestCase):
    def setUp(self):
        self.cfg = config_mod.load(REAL_CONFIG)
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)

    def tearDown(self):
        self.tmpdir.cleanup()

    def _write(self, name: str, content: bytes = b"x") -> Path:
        p = self.root / name
        p.write_bytes(content)
        return p

    def test_conflict_file_deleted_when_original_present(self):
        self._write("20181101_IP-X_1669.jpg")
        conflict = self._write("20181101_IP-X_1669_Conflict.jpg")
        actions = cleanup.plan_cleanup(self.root, self.cfg)
        action = next(a for a in actions if a.path == conflict)
        self.assertEqual(action.status, "delete")

    def test_conflict_file_renamed_when_original_missing(self):
        conflict = self._write("20181101_IP-X_1670_Conflict.jpg")
        actions = cleanup.plan_cleanup(self.root, self.cfg)
        action = next(a for a in actions if a.path == conflict)
        self.assertEqual(action.status, "rename")
        self.assertEqual(action.new_path.name, "20181101_IP-X_1670.jpg")

    def test_pattern_duplicate_deleted_when_identical(self):
        self._write("20181101_IP-X_1669.jpg", b"same bytes")
        dup = self._write("20181101_IP-X_1669_ADMIN_Aug-31-021426-2026.JPG", b"same bytes")
        actions = cleanup.plan_cleanup(self.root, self.cfg)
        action = next(a for a in actions if a.path == dup)
        self.assertEqual(action.status, "delete")

    def test_pattern_duplicate_skipped_when_content_differs(self):
        self._write("20181101_IP-X_1669.jpg", b"original bytes!!")
        dup = self._write("20181101_IP-X_1669_ADMIN_Aug-31-021426-2026.JPG", b"different bytes!")
        actions = cleanup.plan_cleanup(self.root, self.cfg)
        action = next(a for a in actions if a.path == dup)
        self.assertEqual(action.status, "skip_content")

    def test_pattern_duplicate_renamed_when_original_missing(self):
        dup = self._write("20181101_IP-X_1671_ADMIN_Aug-31-021426-2026.JPG")
        actions = cleanup.plan_cleanup(self.root, self.cfg)
        action = next(a for a in actions if a.path == dup)
        self.assertEqual(action.status, "rename")
        self.assertEqual(action.new_path.name, "20181101_IP-X_1671.JPG")

    def test_protected_names_never_touched(self):
        hdr = self._write("20181101_IP-X_1672_HDR.jpg")
        actions = cleanup.plan_cleanup(self.root, self.cfg)
        action = next(a for a in actions if a.path == hdr)
        self.assertEqual(action.status, "protected")

    def test_apply_cleanup_performs_delete_and_rename(self):
        self._write("20181101_IP-X_1669.jpg", b"same")
        dup = self._write("20181101_IP-X_1669_ADMIN_x.jpg", b"same")
        missing_dup = self._write("20181101_IP-X_1680_ADMIN_x.jpg")
        actions = cleanup.plan_cleanup(self.root, self.cfg)
        deleted, renamed, failed = cleanup.apply_cleanup(actions)
        self.assertEqual(failed, [])
        self.assertEqual(deleted, 1)
        self.assertEqual(renamed, 1)
        self.assertFalse(dup.exists())
        self.assertFalse(missing_dup.exists())
        self.assertTrue((self.root / "20181101_IP-X_1680.jpg").exists())


    def test_dry_run_two_variants_missing_original_does_not_crash(self):
        a = self._write("20181101_IP-X_1670_ADMIN_a.JPG", b"same")
        b = self._write("20181101_IP-X_1670_ADMIN_b.JPG", b"same")
        c = self._write("20181101_IP-X_1670_ADMIN_c.JPG", b"diff")
        actions = {x.path: x for x in cleanup.plan_cleanup(self.root, self.cfg)}
        self.assertEqual(actions[a].status, "rename")
        self.assertEqual(actions[b].status, "delete")
        self.assertEqual(actions[c].status, "skip_content")
        deleted, renamed, failed = cleanup.apply_cleanup(list(actions.values()))
        self.assertEqual((deleted, renamed, failed), (1, 1, []))
        self.assertEqual((self.root / "20181101_IP-X_1670.JPG").read_bytes(), b"same")
        self.assertTrue(c.exists())

    def test_pass1_and_pass2_never_rename_onto_same_name(self):
        conflict = self._write("20181101_IP-X_1671_conflict.jpg", b"one")
        variant = self._write("20181101_IP-X_1671_ADMIN.jpg", b"two")
        actions = {x.path: x for x in cleanup.plan_cleanup(self.root, self.cfg)}
        self.assertEqual(actions[conflict].status, "rename")
        self.assertEqual(actions[variant].status, "skip_content")
        cleanup.apply_cleanup(list(actions.values()))
        self.assertEqual((self.root / "20181101_IP-X_1671.jpg").read_bytes(), b"one")
        self.assertEqual(variant.read_bytes(), b"two")

    def test_rename_never_overwrites_file_created_after_planning(self):
        self._write("20181101_IP-X_1672_ADMIN.jpg", b"variant")
        actions = cleanup.plan_cleanup(self.root, self.cfg)
        self._write("20181101_IP-X_1672.jpg", b"appeared later")
        deleted, renamed, failed = cleanup.apply_cleanup(actions)
        self.assertEqual((deleted, renamed, len(failed)), (0, 0, 1))
        self.assertEqual((self.root / "20181101_IP-X_1672.jpg").read_bytes(), b"appeared later")

    def test_synology_eadir_is_ignored(self):
        (self.root / "@eaDir").mkdir()
        self._write("@eaDir/20181101_IP-X_1673_ADMIN.jpg")
        self.assertEqual(cleanup.plan_cleanup(self.root, self.cfg), [])


if __name__ == "__main__":
    unittest.main()

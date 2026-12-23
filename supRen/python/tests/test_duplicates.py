import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from supren import cli, config as config_mod, duplicates

REAL_CONFIG = Path(__file__).resolve().parents[1] / "supren.json"


class TestRemoveDuplicates(unittest.TestCase):
    def setUp(self):
        self.cfg = config_mod.load(REAL_CONFIG)
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)

    def tearDown(self):
        self.tmpdir.cleanup()

    def _file(self, rel: str, data: bytes = b"photo-data") -> Path:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return p

    def _plan(self, **kw):
        return {a.path.name: a for a in duplicates.plan_duplicates(self.root, self.cfg, **kw)}

    def test_old_jpg_with_same_size_is_deleted(self):
        self._file("IMG_1234.JPG")
        keep = self._file("20200102_E-6D_1234.jpg")
        plan = self._plan()
        self.assertEqual(plan["IMG_1234.JPG"].status, "delete")
        self.assertEqual(plan["IMG_1234.JPG"].keep, keep)
        self.assertNotIn(keep.name, plan)

    def test_old_jpeg_is_deleted(self):
        self._file("DSC_0042.jpeg")
        self._file("20200102_S100_0042.jpg")
        self.assertEqual(self._plan()["DSC_0042.jpeg"].status, "delete")

    def test_different_size_is_kept(self):
        self._file("IMG_1234.JPG", b"short")
        self._file("20200102_E-6D_1234.jpg", b"much longer")
        action = self._plan()["IMG_1234.JPG"]
        self.assertEqual(action.status, "skip")
        self.assertIn("size differs", action.detail)

    def test_other_number_is_not_a_duplicate(self):
        self._file("IMG_1234.JPG")
        self._file("20200102_E-6D_1235.jpg")
        self.assertEqual(self._plan(), {})

    def test_other_folder_is_not_a_duplicate(self):
        self._file("a/IMG_1234.JPG")
        self._file("b/20200102_E-6D_1234.jpg")
        self.assertEqual(self._plan(), {})

    def test_only_jpg_and_jpeg(self):
        self._file("IMG_1234.CR2")
        self._file("20200102_E-6D_1234.cr2")
        self._file("IMG_1235.JPG")
        self._file("20200102_E-6D_1235.jpeg")  # renamed file must be .jpg
        self.assertEqual(self._plan(), {})

    def test_content_check(self):
        self._file("IMG_1234.JPG", b"aaaa")
        self._file("20200102_E-6D_1234.jpg", b"bbbb")
        self.assertEqual(self._plan()["IMG_1234.JPG"].status, "delete")
        self.assertEqual(self._plan(content=True)["IMG_1234.JPG"].status, "skip")

    def test_one_matching_renamed_file_is_enough(self):
        self._file("IMG_1234.JPG", b"xxxx")
        self._file("20200102_E-6D_1234.jpg", b"other size")
        self._file("20210305_E-6D_1234.jpg", b"yyyy")
        action = self._plan()["IMG_1234.JPG"]
        self.assertEqual(action.status, "delete")
        self.assertEqual(action.keep.name, "20210305_E-6D_1234.jpg")

    def test_edited_variant_is_not_touched(self):
        self._file("IMG_1234_HDR.jpg")
        self._file("IMG_1234 (1).jpg")
        self._file("20200102_E-6D_1234.jpg")
        self.assertEqual(self._plan(), {})

    def test_recycle_bin_ignored(self):
        self._file("#recycle/IMG_1234.JPG")
        self._file("#recycle/20200102_E-6D_1234.jpg")
        self.assertEqual(self._plan(), {})

    def test_apply_deletes_only_old_file(self):
        old = self._file("IMG_1234.JPG")
        keep = self._file("20200102_E-6D_1234.jpg")
        deleted, failed = duplicates.apply_duplicates(duplicates.plan_duplicates(self.root, self.cfg))
        self.assertEqual((deleted, failed), (1, []))
        self.assertFalse(old.exists())
        self.assertTrue(keep.exists())

    def test_apply_skips_if_renamed_file_is_gone(self):
        old = self._file("IMG_1234.JPG")
        keep = self._file("20200102_E-6D_1234.jpg")
        actions = duplicates.plan_duplicates(self.root, self.cfg)
        keep.unlink()
        deleted, failed = duplicates.apply_duplicates(actions)
        self.assertEqual(deleted, 0)
        self.assertEqual(len(failed), 1)
        self.assertTrue(old.exists())

    def test_cli_dry_run_changes_nothing(self):
        old = self._file("IMG_1234.JPG")
        self._file("20200102_E-6D_1234.jpg")
        out = io.StringIO()
        with redirect_stdout(out):
            rc = cli.main(["remove-duplicates", str(self.root), "--config", str(REAL_CONFIG)])
        self.assertEqual(rc, 0)
        self.assertIn("DELETE", out.getvalue())
        self.assertTrue(old.exists())


if __name__ == "__main__":
    unittest.main()

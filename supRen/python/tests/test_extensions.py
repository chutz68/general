import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from supren import config as config_mod
from supren import extensions, rename

REAL_CONFIG = Path(__file__).resolve().parents[1] / "supren.json"


class TestNameFunctions(unittest.TestCase):
    def test_lowercase_extension(self):
        self.assertEqual(extensions.lowercase_extension("IMG_1234.JPG"), "IMG_1234.jpg")
        self.assertEqual(extensions.lowercase_extension("IMG_1234.HEIC"), "IMG_1234.heic")
        self.assertEqual(extensions.lowercase_extension("My.Trip.JPEG"), "My.Trip.jpeg")
        self.assertEqual(extensions.lowercase_extension("IMG_1234.jpg"), "IMG_1234.jpg")

    def test_stem_is_untouched(self):
        self.assertEqual(extensions.lowercase_extension("20200102_E-6D_1234.JPG"), "20200102_E-6D_1234.jpg")

    def test_no_extension_or_dotfile_unchanged(self):
        self.assertEqual(extensions.lowercase_extension("README"), "README")
        self.assertEqual(extensions.lowercase_extension(".JPG"), ".JPG")

    def test_jpeg_to_jpg(self):
        self.assertEqual(extensions.jpeg_to_jpg("IMG_1234.jpeg"), "IMG_1234.jpg")
        self.assertEqual(extensions.jpeg_to_jpg("IMG_1234.jpg"), "IMG_1234.jpg")
        self.assertEqual(extensions.jpeg_to_jpg(".jpeg"), ".jpeg")


class TestPlanAndApply(unittest.TestCase):
    def setUp(self):
        self.cfg = config_mod.load(REAL_CONFIG)
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)

    def tearDown(self):
        self.tmpdir.cleanup()

    def _touch(self, name: str, content: bytes = b"fake") -> Path:
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
        return p

    def _names(self):
        return sorted(p.name for p in self.root.rglob("*") if p.is_file())

    def test_both_steps_in_one_rename(self):
        self._touch("a.JPG")
        self._touch("b.jpeg")
        self._touch("c.JPEG")
        self._touch("d.jpg")
        actions = extensions.plan_extensions(self.root, self.cfg)
        got = {a.path.name: a.new_path.name for a in actions if a.status == "rename"}
        self.assertEqual(got, {"a.JPG": "a.jpg", "b.jpeg": "b.jpg", "c.JPEG": "c.jpg"})

    def test_subfolders_are_included(self):
        self._touch("2026/trip/x.JPG")
        actions = extensions.plan_extensions(self.root, self.cfg)
        self.assertEqual([a.new_path.name for a in actions], ["x.jpg"])

    def test_jpeg_identical_to_existing_jpg_is_deleted(self):
        self._touch("a.jpeg", b"same")
        self._touch("a.jpg", b"same")
        actions = extensions.plan_extensions(self.root, self.cfg)
        self.assertEqual([(a.path.name, a.status) for a in actions], [("a.jpeg", "delete")])

    def test_jpeg_different_from_existing_jpg_is_skipped(self):
        self._touch("a.jpeg", b"one")
        self._touch("a.jpg", b"two")
        actions = extensions.plan_extensions(self.root, self.cfg)
        self.assertEqual([(a.path.name, a.status) for a in actions], [("a.jpeg", "skip")])

    def test_mov_and_tif_are_lowercased(self):
        self._touch("clip.MOV")
        self._touch("scan.TIF")
        got = sorted(a.new_path.name for a in extensions.plan_extensions(self.root, self.cfg))
        self.assertEqual(got, ["clip.mov", "scan.tif"])

    def test_apply_deletes_identical_jpeg(self):
        self._touch("a.jpeg", b"same")
        self._touch("a.jpg", b"same")
        actions = extensions.plan_extensions(self.root, self.cfg)
        renamed, deleted, failed = extensions.apply_extensions(actions, self.root / "j.json")
        self.assertEqual((renamed, deleted, failed), (0, 1, []))
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["a.jpg", "j.json"])

    def test_apply_and_undo(self):
        self._touch("a.JPG")
        self._touch("b.jpeg")
        journal = self.root / "journal.json"
        actions = extensions.plan_extensions(self.root, self.cfg)
        self.assertEqual(extensions.apply_extensions(actions, journal), (2, 0, []))
        journal_names = sorted(n for n in self._names() if n != "journal.json")
        self.assertEqual(journal_names, ["a.jpg", "b.jpg"])
        self.assertEqual(len(json.loads(journal.read_text())["renames"]), 2)

        self.assertEqual(rename.undo(journal), 2)
        self.assertEqual(sorted(n for n in self._names() if n != "journal.json"), ["a.JPG", "b.jpeg"])


if __name__ == "__main__":
    unittest.main()

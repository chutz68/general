import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from supren import collect_bestof, count_extensions


class _TmpDir(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tmpdir.name)

    def tearDown(self):
        self.tmpdir.cleanup()

    def _write(self, rel: str, content: bytes = b"x") -> Path:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
        return p


class TestCountExtensions(_TmpDir):
    def test_counts_per_case(self):
        for name in ("a.jpg", "b.jpg", "c.JPG", "d.Jpg", "sub/e.MP4", "README", ".hidden"):
            self._write(name)
        c = count_extensions.count_extensions(self.root)
        self.assertEqual(c.total["jpg"], 4)
        self.assertEqual((c.lower["jpg"], c.upper["jpg"], c.mixed["jpg"]), (2, 1, 1))
        self.assertEqual(c.upper["mp4"], 1)
        self.assertEqual(c.no_extension, 2)
        table = count_extensions.format_table(c)
        self.assertIn("TOTAL", table)
        self.assertIn("Files without extension: 2", table)


class TestCollectBestOf(_TmpDir):
    def setUp(self):
        super().setUp()
        self.src = self.root / "photo"
        self.dest = self.root / "out"

    def test_collects_jpgs_by_year(self):
        self._write("photo/2018/Holiday_BestOf/a.jpg")
        self._write("photo/2018/Holiday_BestOf/b.JPG")
        self._write("photo/2018/Holiday_BestOf/c.heic")          # not a jpg
        self._write("photo/2018/Holiday_BestOf/deeper/d.jpg")    # not directly inside
        self._write("photo/2018/Holiday/e.jpg")                  # not a BestOf folder
        self._write("photo/2019/BESTOF/f.jpg")
        self._write("photo/BestOf/g.jpg")                        # wrong level
        folders, actions = collect_bestof.plan_collect(self.src, self.dest)
        self.assertEqual(len(folders), 2)
        got = sorted(str(a.dest.relative_to(self.dest)).replace("\\", "/") for a in actions if a.status == "copy")
        self.assertEqual(got, ["2018/a.jpg", "2018/b.JPG", "2019/f.jpg"])

    def test_existing_target_and_name_clash_are_skipped(self):
        self._write("photo/2018/A_BestOf/a.jpg", b"from A")
        self._write("photo/2018/B_BestOf/a.jpg", b"from B")
        self._write("photo/2018/A_BestOf/old.jpg", b"new")
        self._write("out/2018/old.jpg", b"already there")
        _, actions = collect_bestof.plan_collect(self.src, self.dest)
        copied, failed = collect_bestof.apply_collect(actions)
        self.assertEqual((copied, failed), (1, []))
        self.assertEqual((self.dest / "2018/a.jpg").read_bytes(), b"from A")
        self.assertEqual((self.dest / "2018/old.jpg").read_bytes(), b"already there")

    def test_default_target(self):
        self.assertEqual(collect_bestof.default_target(self.src), self.root.resolve() / "photosBestOf" / "bestof")


if __name__ == "__main__":
    unittest.main()

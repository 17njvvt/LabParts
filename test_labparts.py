import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
from contextlib import redirect_stderr

from labparts import catalog, linked, main, markdown, search


class PartsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.examples = Path(__file__).parent / "examples"

    def add(self, line="ID: A", name="one.part.md"):
        p = self.root / name
        p.write_text("# Board | 模块\n" + line + "\nTags: ADC，温度\nPrivate body\n",
                     encoding="utf-8-sig")
        return p

    def test_unicode_and_or(self):
        items = catalog(self.examples)
        self.assertEqual(len(list(search(items, ["ＡＮＡＬＯＧ"]))), 2)
        self.assertEqual(len(list(search(items, ["光学", "量程"]))), 0)
        self.assertEqual(len(list(search(items, ["光学", "量程"], True))), 2)
        self.assertEqual(next(search(items, ["lumi", "校准"]))["id"], "DEMO-01")

    def test_relative_path_and_scope(self):
        self.add()
        self.add(name="secret.md")
        self.add(name=".skip.part.md")
        items = catalog(self.root)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["path"], "one.part.md")
        self.assertNotIn("Private body", json.dumps(items))
        self.assertIn(r"\|", markdown(items))

    def test_duplicates(self):
        self.add()
        self.add("id: a", "other.part.md")
        with self.assertRaisesRegex(ValueError, "duplicate IDs"):
            catalog(self.root)

    def test_invalid_card(self):
        for bad in ("", "ID: ../bad", "ID: X\nID: Y"):
            self.add(bad)
            with self.assertRaises(ValueError):
                catalog(self.root)

    def test_empty(self):
        self.assertEqual(catalog(self.root), [])

    def test_export(self):
        self.add()
        out = self.root / "index.json"
        args = [str(self.root), "--format", "json", "温度", "--out", str(out)]
        self.assertEqual(main(args), 0)
        original = out.read_bytes()
        self.assertEqual(len(json.loads(original)), 1)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(args), 2)
        self.assertEqual(original, out.read_bytes())

    def test_windows_junction(self):
        path = Mock()
        path.is_symlink.return_value = False
        path.lstat.return_value.st_file_attributes = 1024
        self.assertTrue(linked(path))

    def test_skip_links(self):
        card = self.add()
        try:
            (self.root / "copy.part.md").symlink_to(card)
        except OSError:
            self.skipTest("link creation unavailable")
        self.assertEqual(len(catalog(self.root)), 1)

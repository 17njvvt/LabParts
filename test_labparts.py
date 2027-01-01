import csv
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
from contextlib import redirect_stderr, redirect_stdout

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

    def test_exact_filters(self):
        items = catalog(self.examples)
        self.assertFalse(list(search(items, [], tags=["ana"])))
        self.assertFalse(list(search(items, [], category="sensor")))
        self.assertFalse(list(search(items, [], tags=["analog", "missing"])))
        out = io.StringIO()
        with redirect_stdout(out):
            status = main([str(self.examples), "--tag", "ＡＮＡＬＯＧ", "LUMI", "--any",
                           "meter", "--category", "sensors", "--tag", "光学", "--format", "json"])
        self.assertEqual(status, 0)
        self.assertEqual([x["id"] for x in json.loads(out.getvalue())], ["DEMO-01"])

    def test_check_all_errors_and_no_partial_export(self):
        self.add()
        self.add("ID: a", "copy.part.md")
        self.add("", "bad.part.md")
        (self.root / "broken.part.md").write_bytes(b"\xff")
        report = io.StringIO()
        with redirect_stdout(report):
            self.assertEqual(main([str(self.root), "--check", "--format", "json"]), 2)
        data = json.loads(report.getvalue())
        self.assertEqual(data["parsed"], 2)
        self.assertEqual(len(data["errors"]), 3)
        self.assertEqual(data["errors"][-1]["paths"], ["copy.part.md", "one.part.md"])
        self.assertNotIn("Private body", report.getvalue())
        self.assertNotIn(self.root.name, report.getvalue())
        target = self.root / "report.csv"
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(self.root), "--format", "csv", "--out", str(target)]), 2)
        self.assertFalse(target.exists())

    def test_check_success_and_invalid_combination(self):
        with redirect_stdout(io.StringIO()) as report:
            self.assertEqual(main([str(self.examples), "--check"]), 0)
        self.assertIn("2 cards, 0 problems", report.getvalue())
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(self.examples), "--check", "--tag", "a"]), 2)

    def test_csv_safety(self):
        card = self.add()
        card.write_text('# =1+1\nID: A\nCategory: ＠test\nModel: +"x,y"\n'
                        'Tags: -A，光学\n## Hidden heading\nPrivate body', encoding="utf-8")
        out = self.root / "catalog.csv"
        args = [str(self.root), "--format", "csv", "--out", str(out)]
        self.assertEqual(main(args), 0)
        with out.open(encoding="utf-8", newline="") as src:
            rows = list(csv.reader(src))
        self.assertEqual(rows[0], ["id", "name", "model", "category", "tags"])
        self.assertEqual(rows[1], ["A", "'=1+1", "'+\"x,y\"", "'＠test", "'-A, 光学"])
        with redirect_stderr(io.StringIO()):
            self.assertEqual(main(args), 2)

    def test_csv_empty(self):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(main([str(self.examples), "--format", "csv", "--tag", "absent"]), 0)
        self.assertEqual(len(out.getvalue().splitlines()), 1)

    def test_version(self):
        with redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as status:
            main(["--version"])
        self.assertEqual(status.exception.code, 0)
        self.assertEqual(out.getvalue().strip(), "LabParts 0.1.0")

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

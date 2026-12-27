import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ig_toolkit import FIELDS, caption_stats, inspect_plan, media_path, parse_schedule


class TestToolkit(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def plan(self, *rows):
        path = self.root / "plan.csv"
        with path.open("w", newline="", encoding="utf-8-sig") as file:
            writer = csv.writer(file)
            writer.writerow(FIELDS)
            writer.writerows(rows)
        return path

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(Path(__file__).with_name("ig_toolkit.py")), *map(str, args)],
            capture_output=True, text=True, encoding="utf-8")

    def test_version(self):
        result = self.run_cli("--version")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "2.0.0")

    def test_caption_counts_unicode_and_duplicate_tags(self):
        result = caption_stats("你好 Café #Art #art", max_chars=5, max_tags=1)
        self.assertEqual(result["hashtags"], 2)
        self.assertEqual(result["unique_hashtags"], 1)
        self.assertEqual(set(result["warnings"]),
                         {"duplicate_hashtags", "caption_over_budget", "hashtag_over_budget"})

    def test_empty_caption(self):
        self.assertIn("empty_caption", caption_stats("  ")["warnings"])

    def test_schedule_timezone(self):
        self.assertEqual(parse_schedule("2027-01-05T12:00:00+03:00"),
                         parse_schedule("2027-01-05T09:00:00Z"))
        for bad in ("2027-01-05", "2027-01-05T09:00:00", "not a time"):
            with self.assertRaises(ValueError):
                parse_schedule(bad)

    def test_clean_csv(self):
        (self.root / "photo.jpg").touch()
        path = self.plan(["2027-01-05T09:00:00Z", "photo", "A caption", "photo.jpg", "A landscape"])
        report = inspect_plan(path, media_dir=self.root)
        self.assertEqual((report["rows"], report["errors"], report["warnings"]), (1, 0, 0))

    def test_errors_and_warnings(self):
        path = self.plan(
            ["2027-01-05T09:00:00Z", "photo", "A caption", "missing.jpg", ""],
            ["2027-01-05T12:00:00+03:00", "reel", "a caption", "wrong.png", ""],
            ["no timezone", "photo", "", "../outside.jpg", "landscape"])
        codes = {item["code"] for item in inspect_plan(path, media_dir=self.root)["issues"]}
        self.assertTrue({"missing_alt_text", "media_not_found", "duplicate_schedule",
                         "duplicate_caption", "unexpected_media_extension", "invalid_schedule",
                         "empty_caption", "invalid_media_path"}.issubset(codes))

    def test_drive_absolute_and_traversal(self):
        for value in ("/secret.jpg", "C:/secret.jpg", "C:secret.jpg", "../secret.jpg", ""):
            with self.assertRaises(ValueError):
                media_path(self.root, value)

    def test_bad_headers(self):
        path = self.root / "bad.csv"
        path.write_text("caption,caption\nhello,world\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            inspect_plan(path)

    def test_malformed_row(self):
        path = self.plan(["2027-01-05T09:00:00Z", "photo"])
        result = inspect_plan(path)
        self.assertEqual(result["issues"], [{"row": 2, "code": "malformed_row", "severity": "error"}])

    def test_init_no_overwrite(self):
        path = self.root / "new.csv"
        self.assertEqual(self.run_cli("init", path).returncode, 0)
        original = path.read_bytes()
        self.assertEqual(self.run_cli("init", path).returncode, 2)
        self.assertEqual(original, path.read_bytes())

    def test_cli_json_privacy(self):
        result = self.run_cli("caption", "--text", "Internal launch #art", "--json")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["hashtags"], 1)
        self.assertNotIn("Internal launch", result.stdout)

    def test_cli_error_exit(self):
        path = self.plan(["invalid", "photo", "Caption", "photo.jpg", "landscape"])
        result = self.run_cli("check", path, "--json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["errors"], 1)


if __name__ == "__main__":
    unittest.main()

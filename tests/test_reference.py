"""Verify the public examples using only the files a reader gets."""
import csv
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "studies" / "cascade"


class Reference(unittest.TestCase):
    def test_documented_controls(self):
        with tempfile.TemporaryDirectory() as home:
            def cli(*args):
                result = subprocess.run(
                    [sys.executable, "-B", "-m", "macbench", *args, "--home", home, "--json"],
                    cwd=ROOT, check=True, capture_output=True, text=True, timeout=15,
                )
                return json.loads(result.stdout)

            args = ("run", "--offline", "--matrix", "examples/controls.json",
                    "--request-id", "demo-001")
            first = cli(*args)
            self.assertEqual(first["campaign_id"], cli(*args)["campaign_id"])
            report = cli("report", "--campaign", "latest")["data"]
            self.assertEqual((report["planned"], report["attempted"], report["accepted"]), (2, 2, 1))
            self.assertEqual([r["outcome"] for r in report["rows"]], ["accepted", "rejected"])
            comparison = cli("compare", "--factor", "model", "--base", "latest",
                             "--base-key", "good", "--candidate", "latest",
                             "--candidate-key", "broken")
            self.assertEqual(comparison["data"]["matched"], 1)

    def test_study_totals_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("SHA256SUMS", "README.md", "article.md", "replay.py",
                         "report.md", "report.csv", "summary.json"):
                shutil.copyfile(STUDY / name, root / name)
            cmd = [sys.executable, "-IB", "replay.py"]
            subprocess.run(cmd, cwd=root, check=True, capture_output=True, timeout=10)
            for name in ("report.md", "report.csv"):
                self.assertEqual((root / "out" / name).read_bytes(), (root / name).read_bytes())
            rows = list(csv.DictReader(io.StringIO((root / "out/report.csv").read_text())))
            total, = [r for r in rows if r["name"] == "Total"]
            self.assertEqual([total[key] for key in ("planned", "started", "accepted", "skipped",
                                                     "excluded")], ["24", "23", "9", "1", "3"])
            pilot, = [r for r in rows if r["scope"] == "pilot"]
            self.assertEqual((pilot["started"], pilot["graded"]), ("0", "0"))
            (root / "summary.json").write_text("{}")
            self.assertNotEqual(subprocess.run(cmd, cwd=root, capture_output=True,
                                               timeout=10).returncode, 0)

    def test_local_documentation_links(self):
        pages = [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md"), *STUDY.glob("*.md")]
        for page in pages:
            for url in re.findall(r"\]\(([^)]+)\)", page.read_text(encoding="utf-8")):
                if "://" in url:
                    continue
                target = url.split("#", 1)[0]
                if target:
                    with self.subTest(page=page.name, target=target):
                        path = (page.parent / target).resolve()
                        self.assertIn(ROOT, path.parents)
                        self.assertTrue(path.exists(), target)
